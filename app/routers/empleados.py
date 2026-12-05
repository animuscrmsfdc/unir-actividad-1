"""Endpoints de empleados."""

from typing import Annotated, Any, cast

from fastapi import APIRouter, HTTPException, Path, Query

from app import storage
from app.models import Cargo, Empleado, EmpleadoActualizar, EmpleadoCrear

router = APIRouter()

NO_ENCONTRADO = "Empleado no encontrado"
DUPLICADO = "Ya existe un empleado con ese email"


@router.post("/empleados", status_code=201, response_model=Empleado)
def crear_empleado(datos: EmpleadoCrear) -> dict[str, Any]:
    """Crea un empleado."""
    empleado = storage.crear_empleado(datos.nombre, datos.email, datos.cargo.value, datos.activo)
    if empleado is None:
        raise HTTPException(status_code=409, detail=DUPLICADO)
    return empleado


@router.get("/empleados", response_model=list[Empleado])
def listar_empleados(
    cargo: Annotated[Cargo | None, Query()] = None,
    activo: Annotated[bool | None, Query()] = None,
) -> list[dict[str, Any]]:
    """Lista empleados, filtrando opcionalmente por cargo y estado."""
    valor = cargo.value if cargo is not None else None
    return storage.listar_empleados(valor, activo)


@router.get("/empleados/{id}", response_model=Empleado)
def obtener_empleado(id: Annotated[int, Path()]) -> dict[str, Any]:
    """Devuelve un empleado por id."""
    empleado = storage.obtener_empleado(id)
    if empleado is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return empleado


@router.put("/empleados/{id}", response_model=Empleado)
def actualizar_empleado(id: Annotated[int, Path()], datos: EmpleadoActualizar) -> dict[str, Any]:
    """Actualiza todos los campos de un empleado."""
    resultado = storage.actualizar_empleado(
        id, datos.nombre, datos.email, datos.cargo.value, datos.activo
    )
    if resultado == "no_existe":
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    if resultado == "duplicado":
        raise HTTPException(status_code=409, detail=DUPLICADO)
    return cast(dict[str, Any], resultado)


@router.delete("/empleados/{id}", response_model=Empleado)
def baja_empleado(id: Annotated[int, Path()]) -> dict[str, Any]:
    """Da de baja (activo=False) a un empleado."""
    empleado = storage.baja_empleado(id)
    if empleado is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return empleado
