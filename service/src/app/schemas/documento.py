from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DocumentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    tipo: str
    tamano_bytes: int
    total_fragmentos: int
    estado: str
    fecha_registro: datetime


class FragmentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden: int
    texto: str


class EstadoUpdate(BaseModel):
    estado: Literal["ACTIVO", "ANULADO"]
