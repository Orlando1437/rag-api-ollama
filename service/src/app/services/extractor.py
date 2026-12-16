"""Saca el texto de los archivos cargados."""
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.exceptions.documentos import DocumentoSinTextoException, TipoArchivoNoPermitidoException

TIPOS_PERMITIDOS = {".txt": "txt", ".md": "md", ".pdf": "pdf"}


def tipo_de(nombre_archivo: str) -> str:
    tipo = TIPOS_PERMITIDOS.get(Path(nombre_archivo).suffix.lower())
    if tipo is None:
        raise TipoArchivoNoPermitidoException()
    return tipo


def extraer_texto(contenido: bytes, tipo: str) -> str:
    if tipo == "pdf":
        return _texto_pdf(contenido)
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Archivos guardados en Windows con codificación antigua.
        return contenido.decode("latin-1")


def _texto_pdf(contenido: bytes) -> str:
    try:
        lector = PdfReader(BytesIO(contenido))
        paginas = [pagina.extract_text() or "" for pagina in lector.pages]
    except (PdfReadError, ValueError, KeyError) as e:
        raise DocumentoSinTextoException("El PDF está dañado o protegido y no se pudo leer.") from e
    return "\n\n".join(paginas)
