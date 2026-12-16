from app.core.config import DOCUMENTOS_MAX_MB
from app.exceptions.base import AppException, ConflictException, NotFoundException


class DocumentoNotFoundException(NotFoundException):
    codigo = "documento-no-encontrado"
    titulo = "Documento no encontrado"

    def __init__(self, id_documento: int):
        super().__init__(f"El documento {id_documento} no existe.")


class TipoArchivoNoPermitidoException(AppException):
    http_status = 415
    codigo = "tipo-de-archivo-no-permitido"
    titulo = "Tipo de archivo no permitido"
    mensaje = "Solo se aceptan archivos .txt, .md o .pdf."


class ArchivoMuyGrandeException(AppException):
    http_status = 413
    codigo = "archivo-muy-grande"
    titulo = "Archivo muy grande"

    def __init__(self):
        super().__init__(f"El archivo supera el máximo de {DOCUMENTOS_MAX_MB} MB.")


class DocumentoSinTextoException(AppException):
    http_status = 422
    codigo = "documento-sin-texto"
    titulo = "El documento no tiene texto"
    mensaje = (
        "No se encontró texto en el archivo. Si es un PDF escaneado (imágenes), "
        "primero hay que pasarlo por un OCR."
    )


class DocumentoDuplicadoException(ConflictException):
    codigo = "documento-duplicado"
    titulo = "Documento duplicado"

    def __init__(self, id_documento: int, nombre: str, estado: str):
        mensaje = f"Ya existe un documento con el mismo contenido: '{nombre}' (id {id_documento})."
        if estado == "ANULADO":
            mensaje += " Está anulado: puedes reactivarlo cambiando su estado a ACTIVO."
        super().__init__(mensaje, {"id_documento": id_documento, "estado": estado})
