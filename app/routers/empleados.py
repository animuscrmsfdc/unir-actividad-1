from fastapi import APIRouter, HTTPException

from app import storage
from app.models import Cargo, EmpleadoActualizar, EmpleadoCrear

router = APIRouter()

NO_ENCONTRADO = "Empleado no encontrado"
DUPLICADO = "Ya existe un empleado con ese email"


@router.post("/empleados", status_code=201)
def crear_empleado(datos: EmpleadoCrear):
    empleado = storage.crear_empleado(datos.nombre, datos.email, datos.cargo.value, datos.activo)
    if empleado is None:
        raise HTTPException(status_code=409, detail=DUPLICADO)
    return empleado


@router.get("/empleados")
def listar_empleados(cargo: Cargo | None = None, activo: bool | None = None):
    valor = cargo.value if cargo is not None else None
    return storage.listar_empleados(valor, activo)


@router.get("/empleados/{id}")
def obtener_empleado(id: int):
    empleado = storage.obtener_empleado(id)
    if empleado is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return empleado


@router.put("/empleados/{id}")
def actualizar_empleado(id: int, datos: EmpleadoActualizar):
    resultado = storage.actualizar_empleado(
        id, datos.nombre, datos.email, datos.cargo.value, datos.activo
    )
    if resultado == "no_existe":
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    if resultado == "duplicado":
        raise HTTPException(status_code=409, detail=DUPLICADO)
    return resultado


@router.delete("/empleados/{id}")
def baja_empleado(id: int):
    empleado = storage.baja_empleado(id)
    if empleado is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return empleado
