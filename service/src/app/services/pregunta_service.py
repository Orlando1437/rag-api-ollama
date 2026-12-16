"""El corazón del RAG (Retrieval-Augmented Generation):

1. Recuperar: la pregunta se convierte en vector y se buscan los fragmentos más
   parecidos en PostgreSQL con pgvector (distancia coseno).
2. Aumentar: esos fragmentos se ponen en el mensaje que recibe el modelo.
3. Generar: el modelo responde usando solo esos fragmentos y cita de dónde salió cada dato.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.ollama import OllamaClient
from app.core.config import BUSQUEDA_MARGEN_SIMILITUD, BUSQUEDA_MAX_FRAGMENTOS, BUSQUEDA_MIN_SIMILITUD
from app.models.documento import Documento
from app.models.fragmento import Fragmento
from app.schemas.pregunta import PreguntaCreate
from app.services.prompts import PREFIJO_CONSULTA, SIN_INFORMACION, armar_mensajes


def responder(db: Session, ollama: OllamaClient, datos: PreguntaCreate) -> dict:
    fuentes = buscar_fragmentos(db, ollama, datos.pregunta, datos.documentos,
                                datos.max_fragmentos or BUSQUEDA_MAX_FRAGMENTOS)
    if not fuentes:
        # Sin contexto no se llama al modelo: así no "inventa" una respuesta.
        return {"pregunta": datos.pregunta, "respuesta": SIN_INFORMACION, "fuentes": [], "modelo": None}

    respuesta = ollama.chat(armar_mensajes(datos.pregunta, fuentes))
    return {"pregunta": datos.pregunta, "respuesta": respuesta, "fuentes": fuentes, "modelo": ollama.modelo_chat}


def buscar_fragmentos(
    db: Session, ollama: OllamaClient, pregunta: str, documentos: list[int] | None, cantidad: int
) -> list[dict]:
    vector = ollama.embeddings([PREFIJO_CONSULTA + pregunta])[0]
    distancia = Fragmento.embedding.cosine_distance(vector).label("distancia")

    consulta = (
        select(Fragmento, Documento.nombre, distancia)
        .join(Documento, Documento.id == Fragmento.id_documento)
        .where(Documento.estado == "ACTIVO")
    )
    if documentos:
        consulta = consulta.where(Documento.id.in_(documentos))
    filas = db.execute(consulta.order_by(distancia).limit(cantidad)).all()

    fuentes = []
    mejor = 1 - float(filas[0].distancia) if filas else 0
    for fragmento, nombre_documento, dist in filas:
        similitud = round(1 - float(dist), 4)  # 1 = idéntico, 0 = nada que ver
        # Se usa solo si se parece lo suficiente y no queda muy lejos del mejor resultado.
        if similitud < BUSQUEDA_MIN_SIMILITUD or similitud < mejor - BUSQUEDA_MARGEN_SIMILITUD:
            continue
        fuentes.append({
            "numero": len(fuentes) + 1,
            "id_documento": fragmento.id_documento,
            "documento": nombre_documento,
            "id_fragmento": fragmento.id,
            "orden": fragmento.orden,
            "similitud": similitud,
            "texto": fragmento.texto,
        })
    return fuentes
