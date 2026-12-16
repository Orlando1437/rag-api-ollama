from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.clients.ollama import OllamaClient
from app.core.config import APP_NAME, CORS_ORIGINS
from app.dependencies.database import get_db
from app.dependencies.llm import get_ollama
from app.exceptions.base import AppException
from app.exceptions.handlers import (
    app_exception_handler,
    generic_exception_handler,
    http_exception_handler,
    integrity_error_handler,
    validation_exception_handler,
)
from app.routers import documentos, preguntas

app = FastAPI(
    title=APP_NAME,
    description=(
        "API de preguntas y respuestas sobre tus documentos (RAG) con un LLM local: "
        "FastAPI + PostgreSQL/pgvector + Ollama. Los errores siguen el RFC 9457."
    ),
    version="1.0.0",
    redirect_slashes=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)
app.add_exception_handler(Exception, generic_exception_handler)

app.include_router(documentos.router)
app.include_router(preguntas.router)


@app.get("/", tags=["Estado"], summary="Servicio activo")
def raiz():
    return {"message": f"{APP_NAME} funcionando"}


@app.get("/health", tags=["Estado"], summary="Estado del servicio, la base de datos y Ollama")
def health(db: Session = Depends(get_db), ollama: OllamaClient = Depends(get_ollama)):
    db.execute(text("SELECT 1"))
    estado_ollama = ollama.estado()
    return {
        "status": "ok" if estado_ollama["status"] == "ok" else "degradado",
        "database": "ok",
        "ollama": estado_ollama,
    }
