"""Saca el texto de los archivos cargados."""
import codecs
import logging
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from app.exceptions.documentos import DocumentoSinTextoException, TipoArchivoNoPermitidoException

TIPOS_PERMITIDOS = {".txt": "txt", ".md": "md", ".pdf": "pdf"}

logger = logging.getLogger(__name__)


def tipo_de(nombre_archivo: str) -> str:
    tipo = TIPOS_PERMITIDOS.get(Path(nombre_archivo).suffix.lower())
    if tipo is None:
        raise TipoArchivoNoPermitidoException()
    return tipo


def extraer_texto(contenido: bytes, tipo: str) -> str:
    if tipo == "pdf":
        # PostgreSQL no admite el carácter nulo ni "medios caracteres" (surrogates) en un texto.
        texto = _texto_pdf(contenido).replace("\x00", "")
        return texto.encode("utf-8", "replace").decode("utf-8")
    texto = _decodificar(contenido)
    if "\x00" in texto:
        raise DocumentoSinTextoException("El archivo no es de texto (parece un archivo binario).")
    return texto


def _decodificar(contenido: bytes) -> str:
    try:
        if contenido.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):  # "Unicode" del Bloc de notas
            return contenido.decode("utf-16")
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Archivos guardados en Windows con codificación antigua.
        return contenido.decode("latin-1")


def _texto_pdf(contenido: bytes) -> str:
    try:
        lector = PdfReader(BytesIO(contenido))
        paginas = [pagina.extract_text() or "" for pagina in lector.pages]
    except Exception as e:
        # El archivo viene de fuera: un PDF dañado, cifrado o "bomba" hace fallar a pypdf con
        # excepciones de muchos tipos, y todas significan lo mismo para quien lo sube.
        logger.warning("No se pudo leer un PDF: %s: %s", type(e).__name__, str(e)[:200])
        raise DocumentoSinTextoException("El PDF está dañado o protegido y no se pudo leer.") from e
    return "\n\n".join(paginas)
