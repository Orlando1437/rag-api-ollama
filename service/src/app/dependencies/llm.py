from functools import lru_cache

from app.clients.ollama import OllamaClient
from app.core.config import (
    OLLAMA_MODELO_CHAT,
    OLLAMA_MODELO_EMBEDDINGS,
    OLLAMA_TEMPERATURA,
    OLLAMA_TIMEOUT_SEGUNDOS,
    OLLAMA_URL,
)


@lru_cache(maxsize=1)
def get_ollama() -> OllamaClient:
    """Un solo cliente para toda la app. En las pruebas se reemplaza por uno simulado."""
    return OllamaClient(
        url=OLLAMA_URL,
        modelo_chat=OLLAMA_MODELO_CHAT,
        modelo_embeddings=OLLAMA_MODELO_EMBEDDINGS,
        timeout_segundos=OLLAMA_TIMEOUT_SEGUNDOS,
        temperatura=OLLAMA_TEMPERATURA,
    )
