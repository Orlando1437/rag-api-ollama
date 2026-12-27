import hashlib
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients.ollama import OllamaClient
from app.core.config import (
    DOCUMENTOS_MAX_MB,
    EMBEDDING_DIMENSIONES,
    FRAGMENTO_SOLAPE,
    FRAGMENTO_TAMANO,
)
from app.exceptions.documentos import (
    ArchivoMuyGrandeException,
    DocumentoDuplicadoException,
    DocumentoNotFoundException,
    DocumentoSinTextoException,
)
from app.exceptions.llm import RespuestaLlmInvalidaException
from app.models.documento import Documento
from app.models.fragmento import Fragmento
from app.services import extractor
from app.services.fragmentador import fragmentar
from app.services.prompts import PREFIJO_DOCUMENTO

MAX_BYTES = DOCUMENTOS_MAX_MB * 1024 * 1024
LOTE_EMBEDDINGS = 32  # textos por petición a Ollama
# Caracteres de control, y los que romperían el atributo documento="..." del prompt.
_NO_PERMITIDOS_EN_NOMBRE = re.compile(r'[\x00-\x1f\x7f<>"]')


def crear(db: Session, ollama: OllamaClient, nombre_archivo: str | None, contenido: bytes) -> Documento:
    """Guarda el documento: extrae el texto, lo fragmenta y calcula un embedding por fragmento."""
    nombre = _limpiar_nombre(nombre_archivo)
    tipo = extractor.tipo_de(nombre)
    if len(contenido) > MAX_BYTES:
        raise ArchivoMuyGrandeException()
    if not contenido.strip():
        raise DocumentoSinTextoException("El archivo está vacío.")

    huella = hashlib.sha256(contenido).hexdigest()
    existente = db.scalar(select(Documento).where(Documento.hash_sha256 == huella))
    if existente:
        raise DocumentoDuplicadoException(existente.id, existente.nombre, existente.estado)

    textos = fragmentar(extractor.extraer_texto(contenido, tipo), FRAGMENTO_TAMANO, FRAGMENTO_SOLAPE)
    if not textos:
        raise DocumentoSinTextoException()

    vectores = _embeddings(ollama, textos)
    documento = Documento(
        nombre=nombre[:255],
        tipo=tipo,
        tamano_bytes=len(contenido),
        hash_sha256=huella,
        total_fragmentos=len(textos),
        fragmentos=[
            Fragmento(orden=i, texto=texto, embedding=vector)
            for i, (texto, vector) in enumerate(zip(textos, vectores))
        ],
    )
    db.add(documento)
    db.commit()
    db.refresh(documento)
    return documento


def _limpiar_nombre(nombre_archivo: str | None) -> str:
    """Deja solo el nombre (sin carpetas, sean con / o con \\) y sin caracteres problemáticos."""
    nombre = Path((nombre_archivo or "").replace("\\", "/")).name
    return _NO_PERMITIDOS_EN_NOMBRE.sub("_", nombre).strip() or "documento.txt"


def listar(
    db: Session, limit: int, offset: int, buscar: str | None = None, estado: str | None = None
) -> tuple[list[Documento], int]:
    filtro = select(Documento)
    if buscar:
        # autoescape: un "%" o "_" del usuario se busca tal cual, no como comodín.
        texto = buscar.replace("\x00", "").strip()
        filtro = filtro.where(Documento.nombre.icontains(texto, autoescape=True))
    if estado:
        filtro = filtro.where(Documento.estado == estado)
    total = db.scalar(select(func.count()).select_from(filtro.subquery()))
    items = db.scalars(filtro.order_by(Documento.id.desc()).limit(limit).offset(offset)).all()
    return list(items), total


def obtener(db: Session, id_documento: int) -> Documento:
    documento = db.get(Documento, id_documento)
    if documento is None:
        raise DocumentoNotFoundException(id_documento)
    return documento


def listar_fragmentos(db: Session, id_documento: int, limit: int, offset: int) -> tuple[list[Fragmento], int]:
    documento = obtener(db, id_documento)
    items = db.scalars(
        select(Fragmento)
        .where(Fragmento.id_documento == id_documento)
        .order_by(Fragmento.orden)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(items), documento.total_fragmentos


def cambiar_estado(db: Session, id_documento: int, estado: str) -> Documento:
    documento = obtener(db, id_documento)
    documento.estado = estado
    db.commit()
    return documento


def _embeddings(ollama: OllamaClient, textos: list[str]) -> list[list[float]]:
    vectores: list[list[float]] = []
    for i in range(0, len(textos), LOTE_EMBEDDINGS):
        lote = [PREFIJO_DOCUMENTO + t for t in textos[i:i + LOTE_EMBEDDINGS]]
        vectores.extend(ollama.embeddings(lote))
    if any(len(v) != EMBEDDING_DIMENSIONES for v in vectores):
        raise RespuestaLlmInvalidaException(
            f"El modelo de embeddings no devuelve vectores de {EMBEDDING_DIMENSIONES} dimensiones. "
            "Usa nomic-embed-text o crea una migración para el nuevo tamaño."
        )
    return vectores
