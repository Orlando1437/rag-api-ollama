from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from app.utils.pagination import MAX_ENTERO


class PreguntaCreate(BaseModel):
    pregunta: str = Field(min_length=3, max_length=2000, examples=["¿Cuántos días de vacaciones tengo?"])
    documentos: list[Annotated[int, Field(le=MAX_ENTERO)]] | None = Field(
        default=None, max_length=50, description="Buscar solo en estos documentos (por defecto, en todos)."
    )
    max_fragmentos: int | None = Field(
        default=None, ge=1, le=10, description="Cuántos fragmentos pasar al modelo como contexto."
    )

    @field_validator("pregunta")
    @classmethod
    def _limpiar(cls, valor: str) -> str:
        valor = " ".join(valor.replace("\x00", " ").split())  # sin caracteres nulos
        if len(valor) < 3:
            raise ValueError("La pregunta es muy corta.")
        return valor


class FuenteOut(BaseModel):
    numero: int = Field(description="Número con el que la respuesta cita este fragmento: [1], [2]...")
    id_documento: int
    documento: str
    id_fragmento: int
    orden: int
    similitud: float = Field(description="Parecido con la pregunta: 1 = idéntico, 0 = nada que ver.")
    texto: str


class RespuestaOut(BaseModel):
    pregunta: str
    respuesta: str
    fuentes: list[FuenteOut]
    modelo: str | None = Field(description="Modelo que generó la respuesta (null si no se llamó al modelo).")
