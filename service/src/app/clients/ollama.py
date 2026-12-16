"""Cliente HTTP de Ollama (el servidor que corre el LLM en local).

Solo usa dos endpoints de su API:
- POST /api/embed -> convierte textos en vectores (embeddings).
- POST /api/chat  -> genera la respuesta del modelo de lenguaje.
Los errores de red o de Ollama se convierten en excepciones con mensajes claros.
"""
import re

import httpx

from app.exceptions.llm import (
    ModeloNoDisponibleException,
    OllamaNoDisponibleException,
    RespuestaLlmInvalidaException,
)

# Algunos modelos (como Qwen3) pueden devolver su "razonamiento" entre <think>...</think>.
_RAZONAMIENTO = re.compile(r"<think>.*?</think>", re.DOTALL)


class OllamaClient:
    def __init__(
        self,
        url: str,
        modelo_chat: str,
        modelo_embeddings: str,
        timeout_segundos: float = 120,
        temperatura: float = 0.2,
        transport: httpx.BaseTransport | None = None,  # solo para pruebas (httpx.MockTransport)
    ):
        self.url = url
        self.modelo_chat = modelo_chat
        self.modelo_embeddings = modelo_embeddings
        self.temperatura = temperatura
        self._http = httpx.Client(
            base_url=url, timeout=httpx.Timeout(timeout_segundos, connect=5), transport=transport
        )

    def embeddings(self, textos: list[str]) -> list[list[float]]:
        datos = self._post("/api/embed", {"model": self.modelo_embeddings, "input": textos})
        vectores = datos.get("embeddings")
        if not isinstance(vectores, list) or len(vectores) != len(textos):
            raise RespuestaLlmInvalidaException("Ollama no devolvió un embedding por cada texto.")
        return vectores

    def chat(self, mensajes: list[dict[str, str]]) -> str:
        datos = self._post(
            "/api/chat",
            {
                "model": self.modelo_chat,
                "messages": mensajes,
                "stream": False,
                "think": False,  # respuesta directa, sin el modo "razonamiento"
                "options": {"temperature": self.temperatura},
            },
        )
        try:
            texto = datos["message"]["content"]
        except (KeyError, TypeError) as e:
            raise RespuestaLlmInvalidaException() from e
        return _RAZONAMIENTO.sub("", texto).strip()

    def estado(self) -> dict:
        """Para /health: si Ollama responde y qué modelos faltan descargar."""
        try:
            r = self._http.get("/api/tags", timeout=5)
            r.raise_for_status()
            instalados = {m.get("name", "") for m in r.json().get("models", [])}
        except (httpx.HTTPError, ValueError):
            return {"status": "no disponible", "url": self.url}

        def instalado(modelo: str) -> bool:
            nombre = modelo if ":" in modelo else f"{modelo}:latest"
            return nombre in instalados

        faltantes = [m for m in (self.modelo_chat, self.modelo_embeddings) if not instalado(m)]
        return {
            "status": "ok" if not faltantes else "faltan modelos",
            "modelo_chat": self.modelo_chat,
            "modelo_embeddings": self.modelo_embeddings,
            "modelos_faltantes": faltantes,
        }

    def _post(self, ruta: str, cuerpo: dict) -> dict:
        try:
            r = self._http.post(ruta, json=cuerpo)
        except httpx.TimeoutException as e:
            raise OllamaNoDisponibleException(
                "Ollama tardó demasiado en responder. Prueba de nuevo o usa un modelo más pequeño."
            ) from e
        except httpx.HTTPError as e:
            raise OllamaNoDisponibleException() from e

        if r.status_code == 404:  # Ollama responde 404 cuando el modelo no está descargado
            raise ModeloNoDisponibleException(cuerpo["model"])
        if r.status_code >= 400:
            raise OllamaNoDisponibleException(f"Ollama respondió con error {r.status_code}: {_error(r)}")
        try:
            return r.json()
        except ValueError as e:
            raise RespuestaLlmInvalidaException() from e


def _error(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", r.text))[:300]
    except ValueError:
        return r.text[:300]
