"""Punto de entrada: crea la aplicacion FastAPI y registra los routers."""

import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import storage
from app.routers import contratos, empleados

logger = logging.getLogger("app")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI) -> AsyncIterator[None]:
    """Recarga los datos desde el fichero al arrancar."""
    storage.recargar()
    yield


app = FastAPI(lifespan=ciclo_de_vida, title="API de empleados y contratos laborales")


@app.exception_handler(Exception)
def error_interno(request: Request, exc: Exception) -> JSONResponse:
    """Devuelve un 500 generico y registra el error con un identificador."""
    id_error = uuid.uuid4().hex
    logger.error("Error interno id_error=%s %s: %s", id_error, type(exc).__name__, exc, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Error interno del servidor"})


app.include_router(empleados.router)
app.include_router(contratos.router)
