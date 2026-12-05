import copy
import json
import os
import tempfile
import threading
from datetime import date

bloqueo = threading.RLock()
ruta_fichero = os.environ.get("EMPLEADOS_JSON", "empleados.json")
empleados = json.loads("{}")
contratos = json.loads("{}")
emails = json.loads("{}")
contadores = {"empleado": 1, "contrato": 1}


def configurar(ruta):
    global ruta_fichero
    with bloqueo:
        ruta_fichero = str(ruta)
        recargar()


def vaciar():
    empleados.clear()
    contratos.clear()
    emails.clear()
    contadores["empleado"] = 1
    contadores["contrato"] = 1


def recargar():
    with bloqueo:
        if not os.path.exists(ruta_fichero):
            vaciar()
            return
        with open(ruta_fichero, encoding="utf-8") as fichero:
            datos = json.load(fichero)
        nuevos_empleados = {}
        nuevos_contratos = {}
        nuevos_emails = {}
        for e in datos["empleados"]:
            empleado = {
                "id": int(e["id"]),
                "nombre": str(e["nombre"]),
                "email": str(e["email"]),
                "cargo": str(e["cargo"]),
                "activo": bool(e["activo"]),
            }
            nuevos_empleados[empleado["id"]] = empleado
            nuevos_emails[empleado["email"].lower()] = empleado["id"]
        for c in datos["contratos"]:
            date.fromisoformat(c["fecha_inicio"])
            if c["fecha_fin"] is not None:
                date.fromisoformat(c["fecha_fin"])
            contrato = {
                "id_contrato": int(c["id_contrato"]),
                "id_empleado": int(c["id_empleado"]),
                "fecha_inicio": c["fecha_inicio"],
                "fecha_fin": c["fecha_fin"],
                "salario_anual": float(c["salario_anual"]),
                "tipo": str(c["tipo"]),
            }
            nuevos_contratos[contrato["id_contrato"]] = contrato
        siguiente_empleado = int(datos["siguiente_id_empleado"])
        siguiente_contrato = int(datos["siguiente_id_contrato"])
        if siguiente_empleado < 1 or siguiente_contrato < 1:
            raise ValueError("contadores invalidos")
        empleados.clear()
        empleados.update(nuevos_empleados)
        contratos.clear()
        contratos.update(nuevos_contratos)
        emails.clear()
        emails.update(nuevos_emails)
        contadores["empleado"] = siguiente_empleado
        contadores["contrato"] = siguiente_contrato


def guardar():
    datos = {
        "empleados": list(empleados.values()),
        "contratos": list(contratos.values()),
        "siguiente_id_empleado": contadores["empleado"],
        "siguiente_id_contrato": contadores["contrato"],
    }
    directorio = os.path.dirname(os.path.abspath(ruta_fichero))
    descriptor, temporal = tempfile.mkstemp(dir=directorio, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as fichero:
            json.dump(datos, fichero, ensure_ascii=False)
        os.replace(temporal, ruta_fichero)
    except BaseException:
        if os.path.exists(temporal):
            os.remove(temporal)
        raise


def escribir(operacion):
    with bloqueo:
        copia = (
            copy.deepcopy(empleados),
            copy.deepcopy(contratos),
            copy.deepcopy(emails),
            dict(contadores),
        )
        try:
            resultado = operacion()
            guardar()
        except BaseException:
            empleados.clear()
            empleados.update(copia[0])
            contratos.clear()
            contratos.update(copia[1])
            emails.clear()
            emails.update(copia[2])
            contadores.update(copia[3])
            raise
        return copy.deepcopy(resultado)


def reset():
    def operacion():
        vaciar()

    escribir(operacion)


def listar_empleados(cargo=None, activo=None):
    with bloqueo:
        resultado = []
        for id_empleado in sorted(empleados):
            empleado = empleados[id_empleado]
            if cargo is not None and empleado["cargo"] != cargo:
                continue
            if activo is not None and empleado["activo"] != activo:
                continue
            resultado.append(dict(empleado))
        return resultado


def obtener_empleado(id_empleado):
    with bloqueo:
        empleado = empleados.get(id_empleado)
        if empleado is None:
            return None
        return dict(empleado)


def crear_empleado(nombre, email, cargo, activo):
    def operacion():
        if email.lower() in emails:
            return None
        empleado = {
            "id": contadores["empleado"],
            "nombre": nombre,
            "email": email,
            "cargo": cargo,
            "activo": activo,
        }
        contadores["empleado"] += 1
        empleados[empleado["id"]] = empleado
        emails[email.lower()] = empleado["id"]
        return empleado

    return _escribir_si_cambia(operacion)


def actualizar_empleado(id_empleado, nombre, email, cargo, activo):
    def operacion():
        empleado = empleados.get(id_empleado)
        if empleado is None:
            return "no_existe"
        propietario = emails.get(email.lower())
        if propietario is not None and propietario != id_empleado:
            return "duplicado"
        del emails[empleado["email"].lower()]
        empleado.update(nombre=nombre, email=email, cargo=cargo, activo=activo)
        emails[email.lower()] = id_empleado
        return empleado

    return _escribir_si_cambia(operacion)


def baja_empleado(id_empleado):
    def operacion():
        empleado = empleados.get(id_empleado)
        if empleado is None:
            return None
        empleado["activo"] = False
        return empleado

    return _escribir_si_cambia(operacion)


def crear_contrato(id_empleado, fecha_inicio, fecha_fin, salario_anual, tipo):
    def operacion():
        if id_empleado not in empleados:
            return None
        contrato = {
            "id_contrato": contadores["contrato"],
            "id_empleado": id_empleado,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin,
            "salario_anual": salario_anual,
            "tipo": tipo,
        }
        contadores["contrato"] += 1
        contratos[contrato["id_contrato"]] = contrato
        return contrato

    return _escribir_si_cambia(operacion)


def listar_contratos(id_empleado, vencidos=None):
    with bloqueo:
        if id_empleado not in empleados:
            return None
        hoy = date.today().isoformat()
        resultado = []
        for id_contrato in sorted(contratos):
            contrato = contratos[id_contrato]
            if contrato["id_empleado"] != id_empleado:
                continue
            vencido = contrato["fecha_fin"] is not None and contrato["fecha_fin"] < hoy
            if vencidos is not None and vencido != vencidos:
                continue
            resultado.append(dict(contrato))
        return resultado


class Rechazo(Exception):
    def __init__(self, valor):
        self.valor = valor


def _escribir_si_cambia(operacion):
    def envuelta():
        resultado = operacion()
        if resultado is None or isinstance(resultado, str):
            raise Rechazo(resultado)
        return resultado

    try:
        return escribir(envuelta)
    except Rechazo as rechazo:
        return rechazo.valor


recargar()
