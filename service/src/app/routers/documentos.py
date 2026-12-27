from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Path, Query, UploadFile
from sqlalchemy.orm import Session

from app.clients.ollama import OllamaClient
from app.core.responses import ApiResponse, ok
from app.dependencies.database import get_db
from app.dependencies.llm import get_ollama
from app.schemas.documento import DocumentoOut, EstadoUpdate, FragmentoOut
from app.services import documento_service
from app.utils.pagination import MAX_ENTERO, PaginationParams, paginated_result

IdDocumento = Annotated[int, Path(le=MAX_ENTERO)]

router = APIRouter(prefix="/api/documentos", tags=["Documentos"])


@router.post(
    "",
    status_code=201,
    response_model=ApiResponse,
    summary="Cargar documento",
    description=(
        "Recibe un archivo .txt, .md o .pdf (campo `archivo`), lo divide en fragmentos y calcula "
        "el embedding de cada uno con Ollama. Desde ese momento se puede preguntar sobre él."
    ),
)
def cargar(
    archivo: UploadFile = File(..., description="Archivo .txt, .md o .pdf"),
    db: Session = Depends(get_db),
    ollama: OllamaClient = Depends(get_ollama),
):
    # Se lee un byte más que el máximo: si llega a leerlo, el archivo es muy grande.
    contenido = archivo.file.read(documento_service.MAX_BYTES + 1)
    documento = documento_service.crear(db, ollama, archivo.filename, contenido)
    return ok(DocumentoOut.model_validate(documento), "Documento cargado correctamente")


@router.get(
    "",
    response_model=ApiResponse,
    summary="Listar documentos",
    description="Lista paginada de documentos, del más reciente al más antiguo.",
)
def listar(
    pag: PaginationParams = Depends(),
    buscar: str | None = Query(None, max_length=100, description="Parte del nombre del archivo"),
    estado: Literal["ACTIVO", "ANULADO"] | None = Query(None),
    db: Session = Depends(get_db),
):
    items, total = documento_service.listar(db, pag.limit, pag.offset, buscar, estado)
    datos = [DocumentoOut.model_validate(d) for d in items]
    return ok(paginated_result(datos, total, pag.limit, pag.offset))


@router.get(
    "/{id_documento}",
    response_model=ApiResponse,
    summary="Ver documento",
    description="Datos de un documento.",
)
def obtener(id_documento: IdDocumento, db: Session = Depends(get_db)):
    return ok(DocumentoOut.model_validate(documento_service.obtener(db, id_documento)))


@router.get(
    "/{id_documento}/fragmentos",
    response_model=ApiResponse,
    summary="Ver fragmentos",
    description="Los pedazos en que se dividió el documento, en orden. Útil para revisar la fragmentación.",
)
def listar_fragmentos(id_documento: IdDocumento, pag: PaginationParams = Depends(), db: Session = Depends(get_db)):
    items, total = documento_service.listar_fragmentos(db, id_documento, pag.limit, pag.offset)
    datos = [FragmentoOut.model_validate(f) for f in items]
    return ok(paginated_result(datos, total, pag.limit, pag.offset))


@router.patch(
    "/{id_documento}/estado",
    response_model=ApiResponse,
    summary="Activar o anular documento",
    description="Un documento ANULADO deja de usarse para responder preguntas. No se borra nada.",
)
def cambiar_estado(id_documento: IdDocumento, datos: EstadoUpdate, db: Session = Depends(get_db)):
    documento = documento_service.cambiar_estado(db, id_documento, datos.estado)
    mensaje = "Documento activado correctamente" if datos.estado == "ACTIVO" else "Documento anulado correctamente"
    return ok(DocumentoOut.model_validate(documento), mensaje)
