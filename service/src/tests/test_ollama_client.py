"""El cliente de Ollama contra respuestas simuladas de su API (httpx.MockTransport)."""
import json

import httpx
import pytest

from app.clients.ollama import OllamaClient
from app.exceptions.llm import (
    ModeloNoDisponibleException,
    OllamaNoDisponibleException,
    RespuestaLlmInvalidaException,
)


def _cliente(manejador) -> OllamaClient:
    return OllamaClient("http://ollama", "qwen3:0.6b", "nomic-embed-text", transport=httpx.MockTransport(manejador))


def test_embeddings_envia_modelo_y_textos():
    recibido = {}

    def manejador(request):
        recibido.update(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    assert _cliente(manejador).embeddings(["a", "b"]) == [[0.1, 0.2], [0.3, 0.4]]
    assert recibido == {"model": "nomic-embed-text", "input": ["a", "b"]}


def test_chat_quita_el_razonamiento():
    recibido = {}

    def manejador(request):
        recibido.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "<think>pensando...</think>\n\nSon 30 días [1]."}})

    assert _cliente(manejador).chat([{"role": "user", "content": "hola"}]) == "Son 30 días [1]."
    assert recibido["stream"] is False
    assert recibido["think"] is False
    assert recibido["options"]["temperature"] == 0.2


def test_modelo_no_descargado():
    def manejador(request):
        return httpx.Response(404, json={"error": "model 'qwen3:0.6b' not found"})

    with pytest.raises(ModeloNoDisponibleException) as error:
        _cliente(manejador).chat([])
    assert "ollama pull qwen3:0.6b" in error.value.message


def test_ollama_apagado():
    def manejador(request):
        raise httpx.ConnectError("conexión rechazada")

    with pytest.raises(OllamaNoDisponibleException):
        _cliente(manejador).embeddings(["a"])


def test_ollama_tarda_demasiado():
    def manejador(request):
        raise httpx.ReadTimeout("tiempo agotado")

    with pytest.raises(OllamaNoDisponibleException) as error:
        _cliente(manejador).chat([])
    assert "tardó demasiado" in error.value.message


def test_error_500_de_ollama():
    def manejador(request):
        return httpx.Response(500, json={"error": "sin memoria"})

    with pytest.raises(OllamaNoDisponibleException) as error:
        _cliente(manejador).chat([])
    assert "sin memoria" in error.value.message


def test_embeddings_incompletos():
    def manejador(request):
        return httpx.Response(200, json={"embeddings": [[0.1]]})

    with pytest.raises(RespuestaLlmInvalidaException):
        _cliente(manejador).embeddings(["a", "b"])


def test_estado_detecta_modelos_faltantes():
    def manejador(request):
        return httpx.Response(200, json={"models": [{"name": "nomic-embed-text:latest"}]})

    estado = _cliente(manejador).estado()
    assert estado["status"] == "faltan modelos"
    assert estado["modelos_faltantes"] == ["qwen3:0.6b"]


def test_estado_sin_conexion():
    def manejador(request):
        raise httpx.ConnectError("no")

    assert _cliente(manejador).estado()["status"] == "no disponible"
