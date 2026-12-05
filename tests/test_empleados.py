import json
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import storage

ERROR_404 = {"detail": "Empleado no encontrado"}
ERROR_409 = {"detail": "Ya existe un empleado con ese email"}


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


def leer_fichero(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def assert_422(respuesta):
    assert respuesta.status_code == 422
    assert isinstance(respuesta.json()["detail"], list)


# CA-01
def test_alta_empleado_ok(client):
    respuesta = client.post("/empleados", json=datos_empleado())
    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Ana Ruiz",
        "email": "ana@empresa.com",
        "cargo": "desarrollador",
        "activo": True,
    }


# CA-02
def test_alta_empleado_inactivo(client):
    respuesta = client.post("/empleados", json=datos_empleado(activo=False))
    assert respuesta.status_code == 201
    assert respuesta.json()["activo"] is False


@pytest.mark.parametrize(
    "cambios",
    [
        pytest.param({"email": "no-es-un-email"}, id="CA-03-email-invalido"),
        pytest.param({"cargo": "director"}, id="CA-04-cargo-invalido"),
        pytest.param({"nombre": "A"}, id="CA-05-nombre-corto"),
        pytest.param({"nombre": "a" * 101}, id="CA-06-nombre-largo"),
        pytest.param({"id": 5}, id="CA-09-campo-extra"),
        pytest.param({"nombre": "   "}, id="CA-14-nombre-solo-espacios"),
    ],
)
def test_alta_empleado_invalida_422(client, cambios):
    # CA-03 CA-04 CA-05 CA-06 CA-09 CA-14
    assert_422(client.post("/empleados", json=datos_empleado(**cambios)))
    assert client.get("/empleados").json() == []


# CA-07
def test_alta_nombre_dos_caracteres(client):
    respuesta = client.post("/empleados", json=datos_empleado(nombre="Al"))
    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == "Al"


# CA-08
def test_alta_sin_cargo_422(client):
    cuerpo = datos_empleado()
    del cuerpo["cargo"]
    assert_422(client.post("/empleados", json=cuerpo))


# CA-10
def test_alta_json_invalido_422(client):
    respuesta = client.post(
        "/empleados", content=b'{"nombre":', headers={"Content-Type": "application/json"}
    )
    assert_422(respuesta)


# CA-11
def test_alta_cuerpo_lista_422(client):
    assert_422(client.post("/empleados", json=[]))


# CA-12
def test_alta_email_duplicado_sin_distinguir_mayusculas(client):
    crear_empleado(client)
    respuesta = client.post("/empleados", json=datos_empleado(email="ANA@empresa.com"))
    assert respuesta.status_code == 409
    assert respuesta.json() == ERROR_409


# CA-13
def test_alta_segundo_empleado_id_2(client):
    crear_empleado(client)
    respuesta = client.post("/empleados", json=datos_empleado(email="luis@empresa.com"))
    assert respuesta.status_code == 201
    assert respuesta.json()["id"] == 2


# CA-15
def test_alta_nombre_se_recorta(client):
    respuesta = client.post("/empleados", json=datos_empleado(nombre="  Ana Ruiz  "))
    assert respuesta.status_code == 201
    assert respuesta.json()["nombre"] == "Ana Ruiz"


# CA-16
def test_listado_vacio(client):
    respuesta = client.get("/empleados")
    assert respuesta.status_code == 200
    assert respuesta.json() == []


# CA-17
def test_listado_todos_en_orden(client):
    crear_empleado(client, email="a@empresa.com")
    crear_empleado(client, email="b@empresa.com", activo=False)
    crear_empleado(client, email="c@empresa.com")
    respuesta = client.get("/empleados")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert [e["id"] for e in cuerpo] == [1, 2, 3]
    assert [e["activo"] for e in cuerpo] == [True, False, True]


# CA-18
def test_listado_filtra_por_cargo(client):
    crear_empleado(client, email="a@empresa.com", cargo="desarrollador")
    crear_empleado(client, email="b@empresa.com", cargo="analista")
    crear_empleado(client, email="c@empresa.com", cargo="analista")
    respuesta = client.get("/empleados", params={"cargo": "analista"})
    assert respuesta.status_code == 200
    assert [e["id"] for e in respuesta.json()] == [2, 3]
    assert all(e["cargo"] == "analista" for e in respuesta.json())


# CA-19
def test_listado_filtra_por_activo_false(client):
    crear_empleado(client, email="a@empresa.com")
    crear_empleado(client, email="b@empresa.com", activo=False)
    respuesta = client.get("/empleados", params={"activo": "false"})
    assert respuesta.status_code == 200
    assert [e["id"] for e in respuesta.json()] == [2]


# CA-20
def test_listado_filtros_combinados(client):
    crear_empleado(client, email="a@empresa.com", cargo="analista")
    crear_empleado(client, email="b@empresa.com", cargo="analista", activo=False)
    crear_empleado(client, email="c@empresa.com", cargo="desarrollador")
    respuesta = client.get("/empleados", params={"cargo": "analista", "activo": "true"})
    assert respuesta.status_code == 200
    assert [e["id"] for e in respuesta.json()] == [1]


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"cargo": "director"}, id="CA-21-cargo-invalido"),
        pytest.param({"activo": "quizas"}, id="CA-22-activo-invalido"),
    ],
)
def test_listado_query_invalida_422(client, params):
    # CA-21 CA-22
    assert_422(client.get("/empleados", params=params))


# CA-23
def test_detalle_empleado(client):
    crear_empleado(client)
    respuesta = client.get("/empleados/1")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Ana Ruiz",
        "email": "ana@empresa.com",
        "cargo": "desarrollador",
        "activo": True,
    }


# CA-24
def test_detalle_inexistente_404(client):
    respuesta = client.get("/empleados/99")
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


# CA-25
def test_detalle_id_no_entero_422(client):
    assert_422(client.get("/empleados/abc"))


# CA-26
def test_detalle_id_cero_404(client):
    respuesta = client.get("/empleados/0")
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


# CA-27
def test_actualizar_empleado(client):
    crear_empleado(client)
    nuevo = {"nombre": "Ana Gil", "email": "ana.gil@empresa.com", "cargo": "manager", "activo": True}
    respuesta = client.put("/empleados/1", json=nuevo)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": 1, **nuevo}
    assert client.get("/empleados/1").json() == {"id": 1, **nuevo}


# CA-28
def test_actualizar_inexistente_404(client):
    nuevo = {"nombre": "Ana Gil", "email": "ana.gil@empresa.com", "cargo": "manager", "activo": True}
    respuesta = client.put("/empleados/99", json=nuevo)
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


# CA-29
def test_actualizar_email_invalido_no_cambia(client):
    original = crear_empleado(client)
    nuevo = {"nombre": "Ana Gil", "email": "malo", "cargo": "manager", "activo": True}
    assert_422(client.put("/empleados/1", json=nuevo))
    assert client.get("/empleados/1").json() == original


# CA-30
def test_actualizar_email_de_otro_409(client):
    crear_empleado(client)
    crear_empleado(client, nombre="Luis Paz", email="luis@empresa.com")
    nuevo = {"nombre": "Luis Paz", "email": "ana@empresa.com", "cargo": "soporte", "activo": True}
    respuesta = client.put("/empleados/2", json=nuevo)
    assert respuesta.status_code == 409
    assert respuesta.json() == ERROR_409


# CA-31
def test_actualizar_con_el_mismo_email(client):
    crear_empleado(client)
    nuevo = {"nombre": "Ana Otra", "email": "ana@empresa.com", "cargo": "desarrollador", "activo": True}
    respuesta = client.put("/empleados/1", json=nuevo)
    assert respuesta.status_code == 200
    assert respuesta.json()["nombre"] == "Ana Otra"


# CA-32
def test_actualizar_campo_extra_422(client):
    crear_empleado(client)
    nuevo = {
        "id": 7,
        "nombre": "Ana Gil",
        "email": "ana.gil@empresa.com",
        "cargo": "manager",
        "activo": True,
    }
    assert_422(client.put("/empleados/1", json=nuevo))
    assert client.get("/empleados/1").json()["id"] == 1


# CA-33
def test_actualizar_reactiva_empleado(client):
    crear_empleado(client, activo=False)
    nuevo = {"nombre": "Ana Ruiz", "email": "ana@empresa.com", "cargo": "desarrollador", "activo": True}
    respuesta = client.put("/empleados/1", json=nuevo)
    assert respuesta.status_code == 200
    assert respuesta.json()["activo"] is True


# CA-34
def test_baja_logica(client):
    crear_empleado(client)
    respuesta = client.delete("/empleados/1")
    assert respuesta.status_code == 200
    assert respuesta.json()["id"] == 1
    assert respuesta.json()["activo"] is False
    detalle = client.get("/empleados/1")
    assert detalle.status_code == 200
    assert detalle.json()["activo"] is False


# CA-35
def test_baja_inexistente_404(client):
    respuesta = client.delete("/empleados/99")
    assert respuesta.status_code == 404
    assert respuesta.json() == ERROR_404


# CA-36
def test_baja_idempotente(client):
    crear_empleado(client, activo=False)
    respuesta = client.delete("/empleados/1")
    assert respuesta.status_code == 200
    assert respuesta.json()["activo"] is False


# CA-37
def test_baja_conserva_contratos(client):
    crear_empleado(client)
    contrato = crear_contrato(client)
    assert client.delete("/empleados/1").status_code == 200
    respuesta = client.get("/empleados/1/contratos")
    assert respuesta.status_code == 200
    assert respuesta.json() == [contrato]


# CA-60
def test_persistencia_alta(client, ruta_json):
    crear_empleado(client)
    contenido = leer_fichero(ruta_json)
    assert contenido["empleados"] == [
        {
            "id": 1,
            "nombre": "Ana Ruiz",
            "email": "ana@empresa.com",
            "cargo": "desarrollador",
            "activo": True,
        }
    ]


# CA-61
def test_persistencia_actualizacion(client, ruta_json):
    crear_empleado(client)
    nuevo = {"nombre": "Ana Gil", "email": "ana.gil@empresa.com", "cargo": "manager", "activo": False}
    assert client.put("/empleados/1", json=nuevo).status_code == 200
    assert leer_fichero(ruta_json)["empleados"] == [{"id": 1, **nuevo}]


# CA-62
def test_persistencia_baja(client, ruta_json):
    crear_empleado(client)
    assert client.delete("/empleados/1").status_code == 200
    empleados = leer_fichero(ruta_json)["empleados"]
    assert len(empleados) == 1
    assert empleados[0]["id"] == 1
    assert empleados[0]["activo"] is False


# CA-66
def test_recarga_con_fichero_inexistente(client, ruta_json):
    crear_empleado(client)
    ruta_json.unlink()
    storage.recargar()
    respuesta = client.get("/empleados")
    assert respuesta.status_code == 200
    assert respuesta.json() == []


# CA-67
def test_recarga_con_fichero_corrupto(client, ruta_json):
    crear_empleado(client)
    ruta_json.write_text("{{no json", encoding="utf-8")
    with pytest.raises(Exception):
        storage.recargar()
    assert ruta_json.read_text(encoding="utf-8") == "{{no json"


# CA-68
def test_lecturas_no_releen_ni_reescriben_fichero(client, ruta_json):
    crear_empleado(client)
    externo = json.dumps({"empleados": [], "contratos": [], "siguiente_id_empleado": 1, "siguiente_id_contrato": 1})
    ruta_json.write_text(externo, encoding="utf-8")
    listado = client.get("/empleados")
    detalle = client.get("/empleados/1")
    assert listado.status_code == 200
    assert [e["id"] for e in listado.json()] == [1]
    assert detalle.status_code == 200
    assert detalle.json()["email"] == "ana@empresa.com"
    assert ruta_json.read_text(encoding="utf-8") == externo


# CA-69
def test_peticiones_rechazadas_no_escriben_fichero(client, ruta_json):
    crear_empleado(client)
    contenido = ruta_json.read_bytes()
    mtime = os.stat(ruta_json).st_mtime_ns
    assert_422(client.post("/empleados", json=datos_empleado(email="malo")))
    assert client.get("/empleados/99").status_code == 404
    assert client.put("/empleados/99", json={**datos_empleado(), "activo": True}).status_code == 404
    assert client.post("/empleados", json=datos_empleado()).status_code == 409
    assert ruta_json.read_bytes() == contenido
    assert os.stat(ruta_json).st_mtime_ns == mtime


# CA-70
def test_escritura_atomica_sin_temporales(client, ruta_json):
    crear_empleado(client)
    assert sorted(os.listdir(ruta_json.parent)) == ["empleados.json"]
    assert leer_fichero(ruta_json)["empleados"][0]["id"] == 1


# CA-71
def test_altas_concurrentes(client, ruta_json):
    def alta(i):
        return client.post(
            "/empleados", json=datos_empleado(nombre=f"Empleado {i}", email=f"e{i}@empresa.com")
        )

    with ThreadPoolExecutor(max_workers=10) as pool:
        respuestas = list(pool.map(alta, range(20)))
    assert [r.status_code for r in respuestas] == [201] * 20
    assert sorted(r.json()["id"] for r in respuestas) == list(range(1, 21))
    assert sorted(e["id"] for e in leer_fichero(ruta_json)["empleados"]) == list(range(1, 21))


# CA-72
def test_ruta_configurable(client, tmp_path, monkeypatch):
    directorio_trabajo = tmp_path / "trabajo"
    directorio_trabajo.mkdir()
    monkeypatch.chdir(directorio_trabajo)
    otra = tmp_path / "otra" / "datos.json"
    otra.parent.mkdir()
    storage.configurar(str(otra))
    storage.reset()
    crear_empleado(client)
    assert leer_fichero(otra)["empleados"][0]["email"] == "ana@empresa.com"
    assert not (directorio_trabajo / "empleados.json").exists()


# CA-73
def test_reset_vacia_y_reinicia_ids(client):
    crear_empleado(client)
    crear_empleado(client, email="luis@empresa.com")
    crear_contrato(client)
    storage.reset()
    assert client.get("/empleados").json() == []
    assert crear_empleado(client)["id"] == 1
    assert crear_contrato(client)["id_contrato"] == 1


# CA-74
def test_fallo_de_guardado_devuelve_500_generico(client, monkeypatch):
    def falla(*args, **kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(os, "replace", falla)
    respuesta = client.post("/empleados", json=datos_empleado())
    assert respuesta.status_code == 500
    assert respuesta.json() == {"detail": "Error interno del servidor"}
    assert "disco lleno" not in respuesta.text
    assert "Traceback" not in respuesta.text
    assert str(os.path.dirname(__file__)) not in respuesta.text
    assert "empleados.json" not in respuesta.text


# CA-75
def test_fallo_de_guardado_revierte_estado(client, ruta_json, monkeypatch):
    def falla(*args, **kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(os, "replace", falla)
    primero = client.post("/empleados", json=datos_empleado())
    assert primero.status_code == 500
    assert primero.json() == {"detail": "Error interno del servidor"}
    monkeypatch.undo()
    listado = client.get("/empleados")
    assert listado.status_code == 200
    assert listado.json() == []
    if ruta_json.exists():
        assert leer_fichero(ruta_json)["empleados"] == []
    segundo = client.post("/empleados", json=datos_empleado())
    assert segundo.status_code == 201
    assert segundo.json()["id"] == 1
