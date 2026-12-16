from app.core.config import OLLAMA_URL
from app.exceptions.base import AppException, ServicioNoDisponibleException


class OllamaNoDisponibleException(ServicioNoDisponibleException):
    codigo = "ollama-no-disponible"
    titulo = "Ollama no está disponible"
    mensaje = f"No se pudo conectar con Ollama en {OLLAMA_URL}. Revisa que esté encendido."


class ModeloNoDisponibleException(ServicioNoDisponibleException):
    codigo = "modelo-no-disponible"
    titulo = "Modelo no descargado"

    def __init__(self, modelo: str):
        super().__init__(
            f"El modelo '{modelo}' no está descargado en Ollama. Descárgalo con: ollama pull {modelo}",
            {"modelo": modelo},
        )


class RespuestaLlmInvalidaException(AppException):
    http_status = 502
    codigo = "respuesta-llm-invalida"
    titulo = "Respuesta inválida del modelo"
    mensaje = "Ollama devolvió una respuesta que no se pudo interpretar."
