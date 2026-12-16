"""Las pruebas usan la base rag_api_test (nunca la de trabajo) y deshacen todo al terminar cada una.

Ollama se reemplaza por un cliente simulado: los embeddings se calculan contando palabras,
así la búsqueda por similitud funciona de verdad (sin descargar modelos) y las pruebas
son rápidas y siempre dan lo mismo.
"""

import hashlib
import math
import os
import re
import unicodedata
from pathlib import Path

from dotenv import dotenv_values

_SRC = Path(__file__).resolve().parents[1]

# Antes de importar la app: apuntar DATABASE_URL a la base de pruebas.
_url = os.environ.get("TEST_DATABASE_URL")
if not _url:
    _base = dotenv_values(_SRC / ".env").get("DATABASE_URL")
    if not _base:
        raise RuntimeError("Define TEST_DATABASE_URL o DATABASE_URL en src/.env (ver .env.example)")
    _url = _base.rsplit("/", 1)[0] + "/rag_api_test"
if not _url.rsplit("/", 1)[-1].endswith("_test"):
    raise RuntimeError("Las pruebas solo corren contra una base cuyo nombre termine en _test")
os.environ["DATABASE_URL"] = _url
# Con embeddings de conteo de palabras las similitudes son más bajas que con un modelo real.
os.environ["BUSQUEDA_MIN_SIMILITUD"] = "0.2"
os.environ["BUSQUEDA_MARGEN_SIMILITUD"] = "1"  # sin margen, salvo en la prueba que lo revisa
os.environ["FRAGMENTO_TAMANO"] = "300"
os.environ["FRAGMENTO_SOLAPE"] = "40"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import EMBEDDING_DIMENSIONES  # noqa: E402
from app.core.database import engine  # noqa: E402
from app.dependencies.database import get_db  # noqa: E402
from app.dependencies.llm import get_ollama  # noqa: E402
from app.exceptions.llm import OllamaNoDisponibleException  # noqa: E402
from app.main import app  # noqa: E402

_PALABRAS = re.compile(r"[a-z0-9]+")
_VACIAS = {"el", "la", "los", "las", "un", "una", "de", "del", "y", "o", "en", "que", "por", "para",
           "con", "se", "al", "es", "son", "su", "sus", "lo", "como", "cual", "cuantos", "cuantas", "hay"}


def _vector(texto: str) -> list[float]:
    """Embedding simulado: cada palabra suma 1 en una posición fija (según su hash)."""
    texto = texto.removeprefix("search_document: ").removeprefix("search_query: ")
    texto = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    vector = [0.0] * EMBEDDING_DIMENSIONES
    for palabra in _PALABRAS.findall(texto):
        if palabra in _VACIAS or len(palabra) < 3:
            continue
        palabra = palabra.rstrip("s")  # "vacaciones" y "vacacione" cuentan igual que "vacacion"
        posicion = int(hashlib.md5(palabra.encode()).hexdigest(), 16) % EMBEDDING_DIMENSIONES
        vector[posicion] += 1.0
    norma = math.sqrt(sum(v * v for v in vector)) or 1.0
    if norma == 1.0 and not any(vector):
        vector[0] = 1.0  # pgvector no puede calcular coseno con un vector de ceros
    return [v / norma for v in vector]


class OllamaSimulado:
    modelo_chat = "modelo-simulado"
    modelo_embeddings = "embeddings-simulados"

    def __init__(self):
        self.caido = False
        self.mensajes_chat: list[list[dict]] = []

    def embeddings(self, textos):
        if self.caido:
            raise OllamaNoDisponibleException()
        return [_vector(t) for t in textos]

    def chat(self, mensajes):
        if self.caido:
            raise OllamaNoDisponibleException()
        self.mensajes_chat.append(mensajes)
        return "Respuesta simulada según el fragmento [1]."

    def estado(self):
        return {"status": "no disponible"} if self.caido else {"status": "ok", "modelos_faltantes": []}


@pytest.fixture(scope="session", autouse=True)
def _base_de_pruebas():
    """Recrea las tablas con las migraciones (así también se prueban)."""
    cfg = Config(str(_SRC / "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture
def db():
    conexion = engine.connect()
    transaccion = conexion.begin()
    sesion = Session(
        bind=conexion,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def ollama():
    return OllamaSimulado()


@pytest.fixture
def client(db, ollama):
    def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_ollama] = lambda: ollama
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def cargar(client):
    """Carga un archivo y devuelve el documento creado (verifica el código esperado)."""

    def _cargar(nombre: str, contenido: str | bytes, esperado: int = 201):
        if isinstance(contenido, str):
            contenido = contenido.encode("utf-8")
        r = client.post("/api/documentos", files={"archivo": (nombre, contenido)})
        assert r.status_code == esperado, r.text
        return r.json()["data"] if esperado == 201 else r

    return _cargar


VACACIONES = """Política de vacaciones

Cada trabajador tiene derecho a 30 días de vacaciones pagadas por cada año completo de trabajo.

Las vacaciones se solicitan con al menos 15 días de anticipación a través del jefe directo.
"""

HORARIO = """Horario de oficina

La oficina atiende de lunes a viernes de 8:30 a 17:30. El almuerzo es de 13:00 a 14:00.

Los sábados solo atiende el área de soporte técnico, de 9:00 a 13:00.
"""


def pdf_con_texto(texto: str) -> bytes:
    """Arma un PDF mínimo de una página con el texto indicado (sin librerías extra)."""
    contenido = f"BT /F1 12 Tf 72 720 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(contenido)).encode() + b" >>\nstream\n" + contenido + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = bytearray(b"%PDF-1.4\n")
    posiciones = []
    for i, obj in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    inicio_xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for pos in posiciones:
        salida += f"{pos:010d} 00000 n \n".encode()
    salida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n".encode()
    return bytes(salida)
