"""Carga y guardado de los datos en memoria contra empleados.json."""

import copy
import json
import os
import tempfile
import threading
from collections.abc import Callable
from datetime import date
from os import PathLike
from typing import Any

from app.models import Fichero

bloqueo = threading.RLock()
ruta_fichero = os.environ.get("EMPLEADOS_JSON", "empleados.json")
Registro = dict[str, Any]
Datos = tuple[dict[int, Registro], dict[int, Registro], dict[str, int], Registro]

empleados: dict[int, Registro] = {}
contratos: dict[int, Registro] = {}
emails: dict[str, int] = {}
contadores: dict[str, int] = {"empleado": 1, "contrato": 1}


class ErrorDatos(Exception):
    """El fichero de datos es ilegible o inconsistente."""

    pass


def configurar(ruta: str | PathLike[str]) -> None:
    """Carga los datos de la ruta indicada y la fija como fichero activo."""
    global ruta_fichero
    with bloqueo:
        datos = cargar(str(ruta))
        aplicar(datos)
        ruta_fichero = str(ruta)


def vaciar() -> None:
    """Deja en blanco los datos en memoria y reinicia los contadores."""
    empleados.clear()
    contratos.clear()
    emails.clear()
    contadores["empleado"] = 1
    contadores["contrato"] = 1


def cargar(ruta: str) -> Datos | None:
    """Lee y valida el fichero; devuelve None si no existe."""
    if not os.path.exists(ruta):
        return None
    try:
        with open(ruta, encoding="utf-8") as fichero:
            texto = fichero.read()
        fichero_validado = Fichero.model_validate_json(texto)
    except (OSError, ValueError) as error:
        raise ErrorDatos(str(error)) from error
    datos = fichero_validado.model_dump(mode="json")
    nuevos_empleados: dict[int, Registro] = {}
    nuevos_emails: dict[str, int] = {}
    for empleado in datos["empleados"]:
        email = empleado["email"].lower()
        if empleado["id"] in nuevos_empleados or email in nuevos_emails:
            raise ErrorDatos("empleado duplicado")
        nuevos_empleados[empleado["id"]] = empleado
        nuevos_emails[email] = empleado["id"]
    nuevos_contratos: dict[int, Registro] = {}
    for contrato in datos["contratos"]:
        if contrato["id_contrato"] in nuevos_contratos:
            raise ErrorDatos("contrato duplicado")
        if contrato["id_empleado"] not in nuevos_empleados:
            raise ErrorDatos("empleado inexistente")
        nuevos_contratos[contrato["id_contrato"]] = contrato
    if datos["siguiente_id_empleado"] <= max(nuevos_empleados, default=0):
        raise ErrorDatos("contador de empleados invalido")
    if datos["siguiente_id_contrato"] <= max(nuevos_contratos, default=0):
        raise ErrorDatos("contador de contratos invalido")
    return nuevos_empleados, nuevos_contratos, nuevos_emails, datos


def aplicar(datos: Datos | None) -> None:
    """Sustituye los datos en memoria por los ya validados."""
    if datos is None:
        vaciar()
        return
    nuevos_empleados, nuevos_contratos, nuevos_emails, crudos = datos
    empleados.clear()
    empleados.update(nuevos_empleados)
    contratos.clear()
    contratos.update(nuevos_contratos)
    emails.clear()
    emails.update(nuevos_emails)
    contadores["empleado"] = crudos["siguiente_id_empleado"]
    contadores["contrato"] = crudos["siguiente_id_contrato"]


def recargar() -> None:
    """Vuelve a cargar los datos desde el fichero activo."""
    with bloqueo:
        aplicar(cargar(ruta_fichero))


def guardar() -> None:
    """Guarda los datos de forma atomica en el fichero activo."""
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
            fichero.flush()
            os.fsync(fichero.fileno())
        os.replace(temporal, ruta_fichero)
    except BaseException:
        if os.path.exists(temporal):
            os.remove(temporal)
        raise


def escribir(operacion: Callable[[], Any]) -> Any:
    """Ejecuta una escritura y la guarda; si falla, restaura el estado previo."""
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


def reset() -> None:
    """Vacia todos los datos y persiste el resultado."""

    def operacion() -> None:
        vaciar()

    escribir(operacion)


def listar_empleados(cargo: str | None = None, activo: bool | None = None) -> list[Registro]:
    """Lista empleados ordenados por id, con filtros opcionales."""
    with bloqueo:
        resultado: list[Registro] = []
        for id_empleado in sorted(empleados):
            empleado = empleados[id_empleado]
            if cargo is not None and empleado["cargo"] != cargo:
                continue
            if activo is not None and empleado["activo"] != activo:
                continue
            resultado.append(dict(empleado))
        return resultado


def obtener_empleado(id_empleado: int) -> Registro | None:
    """Devuelve una copia del empleado o None si no existe."""
    with bloqueo:
        empleado = empleados.get(id_empleado)
        if empleado is None:
            return None
        return dict(empleado)


def crear_empleado(nombre: str, email: str, cargo: str, activo: bool) -> Registro | None:
    """Crea un empleado; devuelve None si el email ya existe."""

    def operacion() -> Registro | None:
        if email.lower() in emails:
            return None
        empleado: Registro = {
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


def actualizar_empleado(
    id_empleado: int, nombre: str, email: str, cargo: str, activo: bool
) -> Registro | str:
    """Actualiza un empleado; devuelve "no_existe" o "duplicado" si se rechaza."""

    def operacion() -> Registro | str:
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


def baja_empleado(id_empleado: int) -> Registro | None:
    """Marca el empleado como inactivo; devuelve None si no existe."""

    def operacion() -> Registro | None:
        empleado = empleados.get(id_empleado)
        if empleado is None:
            return None
        empleado["activo"] = False
        return empleado

    return _escribir_si_cambia(operacion)


def crear_contrato(
    id_empleado: int, fecha_inicio: str, fecha_fin: str | None, salario_anual: float, tipo: str
) -> Registro | None:
    """Crea un contrato; devuelve None si el empleado no existe."""

    def operacion() -> Registro | None:
        if id_empleado not in empleados:
            return None
        contrato: Registro = {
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


def listar_contratos(id_empleado: int, vencidos: bool | None = None) -> list[Registro] | None:
    """Lista los contratos de un empleado; None si el empleado no existe."""
    with bloqueo:
        if id_empleado not in empleados:
            return None
        hoy = date.today().isoformat()
        resultado: list[Registro] = []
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
    """Aborta una escritura sin cambios llevando el valor de rechazo."""

    def __init__(self, valor: str | None) -> None:
        self.valor = valor


def _escribir_si_cambia(operacion: Callable[[], Any]) -> Any:
    def envuelta() -> Any:
        resultado = operacion()
        if resultado is None or isinstance(resultado, str):
            raise Rechazo(resultado)
        return resultado

    try:
        return escribir(envuelta)
    except Rechazo as rechazo:
        return rechazo.valor

