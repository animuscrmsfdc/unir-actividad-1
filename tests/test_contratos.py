import json
from datetime import date, timedelta

import pytest

from app import storage

ERROR_404 = {"detail": "Empleado no encontrado"}


def datos_empleado(**cambios):
    datos = {"nombre": "Ana Ruiz", "email": "ana@empresa.com", "cargo": "desarrollador"}
    datos.update(cambios)
    return datos


def crear_empleado(client, **cambios):
    respuesta = client.post("/empleados", json=datos_empleado(**cambios))
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def datos_contrato(**cambios):
    datos = {
        "fecha_inicio": "2024-01-01",
        "fecha_fin": "2024-12-31",
        "salario_anual": 30000.0,
        "tipo": "temporal",
    }
    datos.update(cambios)
    return datos


def crear_contrato(client, id_empleado=1, **cambios):
    respuesta = client.post(f"/empleados/{id_empleado}/contratos", json=datos_contrato(**cambios))
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def assert_422(respuesta):
    assert respuesta.status_code == 422
    assert isinstance(respuesta.json()["detail"], list)


# CA-38
def test_alta_contrato_ok(client):
    crear_empleado(client)
    respuesta = client.post("/empleados/1/contratos", json=datos_contrato())
    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "id_contrato": 1,
        "id_empleado": 1,
        "fecha_inicio": "2024-01-01",
        "fecha_fin": "2024-12-31",
        "salario_anual": 30000.0,
        "tipo": "temporal",
    }


# CA-38
@pytest.mark.parametrize("tipo", ["indefinido", "temporal", "practicas"])
def test_alta_contrato_cada_tipo(client, tipo):
    crear_empleado(client)
    respuesta = client.post("/empleados/1/contratos", json=datos_contrato(tipo=tipo))
    assert respuesta.status_code == 201
    assert respuesta.json()["tipo"] == tipo


# CA-128
def test_alta_contrato_tipo_practicas_con_tilde_422(client):
    crear_empleado(client)
    original = crear_contrato(client)
    assert_422(client.post("/empleados/1/contratos", json=datos_contrato(tipo="pr\u00e1cticas")))
    assert client.get("/empleados/1/contratos").json() == [original]


# CA-39
def test_alta_contrato_sin_fecha_fin(client):
    crear_empleado(client)
    cuerpo = datos_contrato(tipo="indefinido")
    del cuerpo["fecha_fin"]
    respuesta = client.post("/empleados/1/contratos", json=cuerpo)
    assert respuesta.status_code == 201
    assert respuesta.json()["fecha_fin"] is None
    assert respuesta.json()["tipo"] == "indefinido"


# CA-40
def test_alta_contrato_empleado_inexistente_404(client):
    respuesta = client.post("/empleados/99/contratos", json=datos_contrato())
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


@pytest.mark.parametrize(
    "cambios",
    [
        pytest.param({"salario_anual": 0}, id="CA-41-salario-cero"),
        pytest.param({"salario_anual": -100}, id="CA-42-salario-negativo"),
        pytest.param(
            {"fecha_inicio": "2024-06-01", "fecha_fin": "2024-05-31"}, id="CA-43-fin-anterior-a-inicio"
        ),
        pytest.param({"tipo": "becario"}, id="CA-45-tipo-invalido"),
        pytest.param({"fecha_inicio": "01/01/2024"}, id="CA-46-fecha-formato-invalido"),
        pytest.param({"id_empleado": 2}, id="CA-47-campo-extra"),
    ],
)
def test_alta_contrato_invalido_422(client, cambios):
    # CA-41 CA-42 CA-43 CA-45 CA-46 CA-47
    crear_empleado(client)
    assert_422(client.post("/empleados/1/contratos", json=datos_contrato(**cambios)))
    assert client.get("/empleados/1/contratos").json() == []


# CA-44
def test_alta_contrato_fechas_iguales(client):
    crear_empleado(client)
    respuesta = client.post(
        "/empleados/1/contratos",
        json=datos_contrato(fecha_inicio="2024-06-01", fecha_fin="2024-06-01"),
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["fecha_inicio"] == respuesta.json()["fecha_fin"] == "2024-06-01"


# CA-48
def test_alta_contrato_sin_fecha_inicio_422(client):
    crear_empleado(client)
    cuerpo = datos_contrato()
    del cuerpo["fecha_inicio"]
    assert_422(client.post("/empleados/1/contratos", json=cuerpo))


# CA-49
def test_alta_contrato_empleado_inactivo(client):
    crear_empleado(client, activo=False)
    respuesta = client.post("/empleados/1/contratos", json=datos_contrato())
    assert respuesta.status_code == 201
    assert respuesta.json()["id_empleado"] == 1


# CA-50
def test_alta_contrato_solapado(client):
    crear_empleado(client)
    crear_contrato(client)
    respuesta = client.post(
        "/empleados/1/contratos",
        json=datos_contrato(fecha_inicio="2024-06-01", fecha_fin="2025-06-01"),
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["id_contrato"] == 2


# CA-51
def test_contador_de_contratos_global(client):
    crear_empleado(client)
    crear_empleado(client, email="luis@empresa.com")
    crear_contrato(client, 1)
    respuesta = client.post("/empleados/2/contratos", json=datos_contrato())
    assert respuesta.status_code == 201
    assert respuesta.json()["id_contrato"] == 2
    assert respuesta.json()["id_empleado"] == 2


# CA-52
def test_listado_solo_contratos_del_empleado(client):
    crear_empleado(client)
    crear_empleado(client, email="luis@empresa.com")
    crear_contrato(client, 1)
    crear_contrato(client, 2)
    crear_contrato(client, 1)
    respuesta = client.get("/empleados/1/contratos")
    assert respuesta.status_code == 200
    assert [c["id_contrato"] for c in respuesta.json()] == [1, 3]
    assert all(c["id_empleado"] == 1 for c in respuesta.json())


# CA-53
def test_listado_contratos_vacio(client):
    crear_empleado(client)
    respuesta = client.get("/empleados/1/contratos")
    assert respuesta.status_code == 200
    assert respuesta.json() == []


# CA-54
def test_listado_contratos_empleado_inexistente_404(client):
    respuesta = client.get("/empleados/99/contratos")
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


def crear_contratos_vencido_y_vigente(client):
    crear_empleado(client)
    vencido = crear_contrato(client, fecha_inicio="2019-01-01", fecha_fin="2020-12-31")
    futuro = (date.today() + timedelta(days=3650)).isoformat()
    vigente = crear_contrato(client, fecha_inicio="2024-01-01", fecha_fin=futuro)
    return vencido, vigente


# CA-55
def test_listado_vencidos_true(client):
    vencido, _ = crear_contratos_vencido_y_vigente(client)
    respuesta = client.get("/empleados/1/contratos", params={"vencidos": "true"})
    assert respuesta.status_code == 200
    assert respuesta.json() == [vencido]


# CA-56
def test_listado_vencidos_false(client):
    _, vigente = crear_contratos_vencido_y_vigente(client)
    respuesta = client.get("/empleados/1/contratos", params={"vencidos": "false"})
    assert respuesta.status_code == 200
    assert respuesta.json() == [vigente]


# CA-57
def test_contrato_sin_fecha_fin_no_vence(client):
    crear_empleado(client)
    cuerpo = datos_contrato(tipo="indefinido")
    del cuerpo["fecha_fin"]
    assert client.post("/empleados/1/contratos", json=cuerpo).status_code == 201
    respuesta = client.get("/empleados/1/contratos", params={"vencidos": "true"})
    assert respuesta.status_code == 200
    assert respuesta.json() == []


# CA-58
def test_contrato_que_termina_hoy_no_vence(client):
    crear_empleado(client)
    crear_contrato(client, fecha_inicio="2024-01-01", fecha_fin=date.today().isoformat())
    respuesta = client.get("/empleados/1/contratos", params={"vencidos": "true"})
    assert respuesta.status_code == 200
    assert respuesta.json() == []
    assert len(client.get("/empleados/1/contratos", params={"vencidos": "false"}).json()) == 1


# CA-59
def test_listado_vencidos_invalido_422(client):
    crear_empleado(client)
    assert_422(client.get("/empleados/1/contratos", params={"vencidos": "quizas"}))


# CA-63
def test_persistencia_contrato(client, ruta_json):
    crear_empleado(client)
    contrato = crear_contrato(client)
    contenido = json.loads(ruta_json.read_text(encoding="utf-8"))
    assert contenido["contratos"] == [contrato]


# CA-64
def test_recarga_conserva_datos(client):
    empleado = crear_empleado(client)
    contrato = crear_contrato(client)
    storage.recargar()
    detalle = client.get("/empleados/1")
    contratos = client.get("/empleados/1/contratos")
    assert detalle.status_code == 200
    assert detalle.json() == empleado
    assert contratos.status_code == 200
    assert contratos.json() == [contrato]


# CA-65
def test_recarga_no_reutiliza_ids(client):
    crear_empleado(client)
    crear_contrato(client)
    storage.recargar()
    empleado = crear_empleado(client, email="luis@empresa.com")
    contrato = crear_contrato(client, 2)
    assert empleado["id"] == 2
    assert contrato["id_contrato"] == 2
