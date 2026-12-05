import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import contratos, empleados

logger = logging.getLogger("app")

app = FastAPI(title="API de empleados y contratos laborales")


@app.exception_handler(Exception)
def error_interno(request: Request, exc: Exception):
    logger.error("Error interno", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Error interno del servidor"})


app.include_router(empleados.router)
app.include_router(contratos.router)
