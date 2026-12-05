"""Modelos Pydantic y enums de la API."""

from datetime import date
from enum import Enum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool, field_validator, model_validator


class Cargo(str, Enum):
    """Cargos posibles de un empleado."""

    desarrollador = "desarrollador"
    analista = "analista"
    manager = "manager"
    soporte = "soporte"


class TipoContrato(str, Enum):
    """Tipos de contrato laboral."""

    indefinido = "indefinido"
    temporal = "temporal"
    practicas = "practicas"


class EmpleadoCrear(BaseModel):
    """Cuerpo de la peticion para crear un empleado."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    cargo: Cargo
    activo: StrictBool = True


class EmpleadoActualizar(BaseModel):
    """Cuerpo de la peticion para actualizar un empleado."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    cargo: Cargo
    activo: StrictBool


class Empleado(BaseModel):
    """Empleado tal como se devuelve en las respuestas."""

    id: int
    nombre: str
    email: str
    cargo: Cargo
    activo: bool


class ContratoCrear(BaseModel):
    """Cuerpo de la peticion para crear un contrato."""

    model_config = ConfigDict(extra="forbid")

    fecha_inicio: date
    fecha_fin: date | None = None
    salario_anual: float = Field(gt=0, allow_inf_nan=False)
    tipo: TipoContrato

    @model_validator(mode="after")
    def comprobar_fechas(self) -> Self:
        if self.fecha_fin is not None and self.fecha_fin < self.fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")
        return self


class Contrato(BaseModel):
    """Contrato tal como se devuelve en las respuestas."""

    id_contrato: int
    id_empleado: int
    fecha_inicio: date
    fecha_fin: date | None
    salario_anual: float
    tipo: TipoContrato


class EmpleadoFichero(BaseModel):
    """Empleado tal como se valida al leer empleados.json."""

    model_config = ConfigDict(extra="forbid", strict=True)

    id: int = Field(gt=0)
    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    cargo: Cargo
    activo: bool

    @field_validator("nombre", mode="before")
    @classmethod
    def recortar_nombre(cls, valor: Any) -> Any:
        if isinstance(valor, str):
            return valor.strip()
        return valor


class ContratoFichero(BaseModel):
    """Contrato tal como se valida al leer empleados.json."""

    model_config = ConfigDict(extra="forbid", strict=True)

    id_contrato: int = Field(gt=0)
    id_empleado: int = Field(gt=0)
    fecha_inicio: date
    fecha_fin: date | None
    salario_anual: float = Field(gt=0, allow_inf_nan=False)
    tipo: TipoContrato

    @model_validator(mode="after")
    def comprobar_fechas(self) -> Self:
        if self.fecha_fin is not None and self.fecha_fin < self.fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")
        return self


class Fichero(BaseModel):
    """Estructura completa de empleados.json."""

    model_config = ConfigDict(extra="forbid", strict=True)

    empleados: list[EmpleadoFichero]
    contratos: list[ContratoFichero]
    siguiente_id_empleado: int = Field(ge=1)
    siguiente_id_contrato: int = Field(ge=1)
