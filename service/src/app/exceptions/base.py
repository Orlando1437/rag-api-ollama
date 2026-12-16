class AppException(Exception):
    """Error de negocio: el manejador global lo convierte en un error RFC 9457.

    Cada subclase define su estado HTTP, un `codigo` (identifica el error y forma el "type")
    y un `titulo` corto. El mensaje concreto (`detail`) se pasa al lanzarla.
    """

    http_status: int = 400
    codigo: str = "solicitud-invalida"
    titulo: str = "Solicitud inválida"
    mensaje: str = "La solicitud no es válida."

    def __init__(self, message: str | None = None, data: dict | None = None):
        self.message = message or self.mensaje
        super().__init__(self.message)
        self.data = data


class NotFoundException(AppException):
    http_status = 404
    codigo = "no-encontrado"
    titulo = "Recurso no encontrado"
    mensaje = "El recurso solicitado no existe."


class ConflictException(AppException):
    http_status = 409
    codigo = "conflicto"
    titulo = "Conflicto con un registro existente"
    mensaje = "El registro entra en conflicto con otro existente."


class ServicioNoDisponibleException(AppException):
    http_status = 503
    codigo = "servicio-no-disponible"
    titulo = "Servicio no disponible"
    mensaje = "Un servicio necesario no está disponible. Intenta de nuevo en unos momentos."
