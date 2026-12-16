"""Formato de las respuestas.

- Éxito: {success, message, data} (igual que mis otras APIs).
- Error: "Problem Details" del RFC 9457 (application/problem+json). Además de los campos
  del estándar (type, title, status, detail, instance) se agregan como extensiones
  success, message y data, para que un cliente que ya lee {success, message} siga funcionando.
"""
from http import HTTPStatus
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.config import ERRORES_URL_BASE

PROBLEM_JSON = "application/problem+json"


class ApiResponse(BaseModel):
    success: bool
    message: str
    data: Any = None


def ok(data: Any = None, message: str = "Operación realizada correctamente") -> ApiResponse:
    return ApiResponse(success=True, message=message, data=data)


def problema(
    request: Request,
    http_status: int,
    message: str,
    codigo: str | None = None,
    titulo: str | None = None,
    data: Any = None,
) -> JSONResponse:
    """Respuesta de error RFC 9457.

    Con `codigo`, "type" apunta a la sección de ese error en docs/errores.md.
    Sin `codigo` se usa "about:blank" y el título es el nombre del estado HTTP, como pide el RFC.
    """
    contenido = {
        "type": f"{ERRORES_URL_BASE}#{codigo}" if codigo else "about:blank",
        "title": titulo if codigo and titulo else HTTPStatus(http_status).phrase,
        "status": http_status,
        "detail": message,
        "instance": request.url.path,
        "success": False,
        "message": message,
        "data": data,
    }
    return JSONResponse(status_code=http_status, content=contenido, media_type=PROBLEM_JSON)
