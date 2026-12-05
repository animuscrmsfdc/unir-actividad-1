from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool, model_validator


class Cargo(str, Enum):
    desarrollador = "desarrollador"
    analista = "analista"
    manager = "manager"
    soporte = "soporte"


class TipoContrato(str, Enum):
    indefinido = "indefinido"
    temporal = "temporal"
    practicas = "practicas"


class EmpleadoCrear(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    cargo: Cargo
    activo: StrictBool = True


class EmpleadoActualizar(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    cargo: Cargo
    activo: StrictBool


class Empleado(BaseModel):
    id: int
    nombre: str
    email: str
    cargo: Cargo
    activo: bool


class ContratoCrear(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fecha_inicio: date
    fecha_fin: date | None = None
    salario_anual: float = Field(gt=0, allow_inf_nan=False)
    tipo: TipoContrato

    @model_validator(mode="after")
    def comprobar_fechas(self):
        if self.fecha_fin is not None and self.fecha_fin < self.fecha_inicio:
            raise ValueError("fecha_fin no puede ser anterior a fecha_inicio")
        return self


class Contrato(BaseModel):
    id_contrato: int
    id_empleado: int
    fecha_inicio: date
    fecha_fin: date | None
    salario_anual: float
    tipo: TipoContrato
