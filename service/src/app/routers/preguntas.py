from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.clients.ollama import OllamaClient
from app.core.responses import ApiResponse, ok
from app.dependencies.database import get_db
from app.dependencies.llm import get_ollama
from app.schemas.pregunta import PreguntaCreate, RespuestaOut
from app.services import pregunta_service

router = APIRouter(prefix="/api/preguntas", tags=["Preguntas"])


@router.post(
    "",
    response_model=ApiResponse,
    summary="Hacer una pregunta",
    description=(
        "Busca los fragmentos más parecidos a la pregunta y el modelo responde usando solo esos "
        "fragmentos, citando cada dato con [1], [2]... Si ningún fragmento se parece lo suficiente, "
        "responde que no encontró la información sin llamar al modelo."
    ),
)
def preguntar(
    datos: PreguntaCreate,
    db: Session = Depends(get_db),
    ollama: OllamaClient = Depends(get_ollama),
):
    resultado = pregunta_service.responder(db, ollama, datos)
    return ok(RespuestaOut.model_validate(resultado), "Respuesta generada correctamente")
