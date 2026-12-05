from fastapi import APIRouter, HTTPException

from app import storage
from app.models import ContratoCrear

router = APIRouter()

NO_ENCONTRADO = "Empleado no encontrado"


@router.post("/empleados/{id}/contratos", status_code=201)
def crear_contrato(id: int, datos: ContratoCrear):
    fecha_fin = datos.fecha_fin.isoformat() if datos.fecha_fin is not None else None
    contrato = storage.crear_contrato(
        id, datos.fecha_inicio.isoformat(), fecha_fin, datos.salario_anual, datos.tipo.value
    )
    if contrato is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return contrato


@router.get("/empleados/{id}/contratos")
def listar_contratos(id: int, vencidos: bool | None = None):
    contratos = storage.listar_contratos(id, vencidos)
    if contratos is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return contratos
