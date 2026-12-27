import os
from pathlib import Path

from dotenv import load_dotenv

# En local se lee src/.env; en Docker las variables vienen de docker-compose.yml.
# No pisa variables que ya existan (así las pruebas pueden usar otra base).
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _requerida(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre} (ver src/.env.example)")
    return valor


def _con_driver(url: str) -> str:
    """Acepta el enlace "postgresql://..." y le pone el driver psycopg."""
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url.removeprefix(prefijo)
    return url


DATABASE_URL: str = _con_driver(_requerida("DATABASE_URL"))

APP_NAME: str = os.getenv("APP_NAME", "rag-api-ollama")
CORS_ORIGINS: list[str] = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()
]

# --- Ollama (LLM local) ---------------------------------------------------------------------
OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11435").rstrip("/")
OLLAMA_MODELO_CHAT: str = os.getenv("OLLAMA_MODELO_CHAT", "qwen3:0.6b")
OLLAMA_MODELO_EMBEDDINGS: str = os.getenv("OLLAMA_MODELO_EMBEDDINGS", "nomic-embed-text")
OLLAMA_TIMEOUT_SEGUNDOS: float = float(os.getenv("OLLAMA_TIMEOUT_SEGUNDOS", "120"))
OLLAMA_TEMPERATURA: float = float(os.getenv("OLLAMA_TEMPERATURA", "0.2"))

# Tamaño de los vectores de nomic-embed-text. Está fijo en la tabla "fragmentos":
# cambiar de modelo de embeddings con otro tamaño requiere una migración.
EMBEDDING_DIMENSIONES: int = 768

# --- Documentos y búsqueda -----------------------------------------------------------------
DOCUMENTOS_MAX_MB: int = int(os.getenv("DOCUMENTOS_MAX_MB", "5"))
FRAGMENTO_TAMANO: int = int(os.getenv("FRAGMENTO_TAMANO", "500"))
FRAGMENTO_SOLAPE: int = int(os.getenv("FRAGMENTO_SOLAPE", "80"))
BUSQUEDA_MAX_FRAGMENTOS: int = int(os.getenv("BUSQUEDA_MAX_FRAGMENTOS", "4"))
# Similitud mínima para usar un fragmento. Con nomic-embed-text en español, textos sin relación
# suelen quedar entre 0.45 y 0.58 y los relacionados apenas sobre 0.6: 0.55 se eligió con evals/.
BUSQUEDA_MIN_SIMILITUD: float = float(os.getenv("BUSQUEDA_MIN_SIMILITUD", "0.55"))
# Además se descartan los fragmentos que quedan muy por debajo del mejor resultado.
BUSQUEDA_MARGEN_SIMILITUD: float = float(os.getenv("BUSQUEDA_MARGEN_SIMILITUD", "0.10"))

DEFAULT_PAGE_LIMIT: int = int(os.getenv("DEFAULT_PAGE_LIMIT", "50"))
MAX_PAGE_LIMIT: int = int(os.getenv("MAX_PAGE_LIMIT", "200"))

# Base del campo "type" de los errores RFC 9457 (cada error tiene su sección en ese documento).
ERRORES_URL_BASE: str = os.getenv(
    "ERRORES_URL_BASE", "https://github.com/Orlando1437/rag-api-ollama/blob/main/docs/errores.md"
)
