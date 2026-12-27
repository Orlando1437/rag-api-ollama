import json
import logging

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.responses import problema
from app.exceptions.base import AppException

logger = logging.getLogger(__name__)

# Mensaje según el tipo de restricción (los nombres siguen CONVENCION_NOMBRES de core/database.py).
_MENSAJES_RESTRICCION = {
    "uq": "Ya existe un registro con esos datos.",
    "fk": "El registro relacionado no existe o no se puede usar.",
    "ck": "Algún dato no cumple las reglas permitidas.",
}


def app_exception_handler(request: Request, exc: AppException):
    return problema(request, exc.http_status, exc.message, exc.codigo, exc.titulo, exc.data)


def http_exception_handler(request: Request, exc: StarletteHTTPException):
    mensajes = {404: "La ruta solicitada no existe.", 405: "Método no permitido."}
    return problema(request, exc.status_code, mensajes.get(exc.status_code, str(exc.detail)))


def validation_exception_handler(request: Request, exc: RequestValidationError):
    errores = [_serializable(e) for e in exc.errors()]
    primero = errores[0] if errores else {}
    campo = ".".join(str(p) for p in primero.get("loc", []) if p not in ("body", "query", "path"))
    mensaje = primero.get("msg", "Datos no válidos.").removeprefix("Value error, ")
    if campo:
        mensaje = f"{campo}: {mensaje}"
    return problema(request, 422, mensaje, "datos-invalidos", "Datos inválidos", {"errores": errores})


def _serializable(error: dict) -> dict:
    """El error trae lo que envió el cliente (NaN, bytes...): si no cabe en JSON, se omite."""
    try:
        limpio = jsonable_encoder(error)
        json.dumps(limpio, allow_nan=False, ensure_ascii=False).encode("utf-8")
        return limpio
    except (TypeError, ValueError):
        return jsonable_encoder({k: v for k, v in error.items() if k not in ("input", "ctx")})


def integrity_error_handler(request: Request, exc: IntegrityError):
    restriccion = getattr(getattr(exc.orig, "diag", None), "constraint_name", None) or ""
    mensaje = _MENSAJES_RESTRICCION.get(restriccion[:2], "No se pudo guardar el registro.")
    if not restriccion or restriccion.startswith("pk_"):
        logger.exception("Error de integridad sin restricción conocida")
    return problema(request, 409, mensaje, "conflicto", "Conflicto con un registro existente",
                    {"restriccion": restriccion} if restriccion else None)


def generic_exception_handler(request: Request, exc: Exception):
    logger.exception("Error no controlado en %s %s", request.method, request.url.path)
    return problema(request, 500, "Error interno del servidor.")
