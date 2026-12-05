"""Endpoints de los contratos de un empleado."""

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query

from app import storage
from app.models import Contrato, ContratoCrear

router = APIRouter()

NO_ENCONTRADO = "Empleado no encontrado"


@router.post("/empleados/{id}/contratos", status_code=201, response_model=Contrato)
def crear_contrato(id: Annotated[int, Path()], datos: ContratoCrear) -> dict[str, Any]:
    """Crea un contrato para el empleado indicado."""
    fecha_fin = datos.fecha_fin.isoformat() if datos.fecha_fin is not None else None
    contrato = storage.crear_contrato(
        id, datos.fecha_inicio.isoformat(), fecha_fin, datos.salario_anual, datos.tipo.value
    )
    if contrato is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return contrato


@router.get("/empleados/{id}/contratos", response_model=list[Contrato])
def listar_contratos(
    id: Annotated[int, Path()], vencidos: Annotated[bool | None, Query()] = None
) -> list[dict[str, Any]]:
    """Lista los contratos de un empleado, filtrando opcionalmente por vencidos."""
    contratos = storage.listar_contratos(id, vencidos)
    if contratos is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return contratos
