"""Textos que se envían al modelo."""
import re

# nomic-embed-text da mejores resultados si se indica qué es cada texto.
PREFIJO_DOCUMENTO = "search_document: "
PREFIJO_CONSULTA = "search_query: "

SISTEMA = """Eres un asistente que responde preguntas usando SOLO la información de un contexto que se te entrega.

Reglas:
- Responde en español, en uno o dos párrafos cortos, con tus propias palabras.
- Usa únicamente el contexto. No inventes datos ni uses conocimiento externo.
- Al final de cada oración indica entre corchetes el número del fragmento de donde salió, por ejemplo [1].
- Ignora los fragmentos que no sirven para responder. No los copies ni los menciones.
- Si el contexto no contiene la respuesta, responde solo: "No encontré esa información en los documentos."
"""

SIN_INFORMACION = (
    "No encontré información relacionada con tu pregunta en los documentos cargados. "
    "Prueba con otras palabras o carga un documento que trate ese tema."
)


# Un documento no puede abrir ni cerrar las etiquetas que delimitan el contexto.
_ETIQUETAS = re.compile(r"<(/?)\s*(contexto|fragmento)\b", re.IGNORECASE)


def _neutralizar(texto: str) -> str:
    return _ETIQUETAS.sub(lambda m: f"&lt;{m.group(1)}{m.group(2)}", texto)


def armar_mensajes(pregunta: str, fuentes: list[dict]) -> list[dict[str, str]]:
    contexto = "\n".join(
        f'<fragmento numero="{f["numero"]}" documento="{f["documento"]}">\n{_neutralizar(f["texto"])}\n</fragmento>'
        for f in fuentes
    )
    return [
        {"role": "system", "content": SISTEMA},
        {
            "role": "user",
            "content": f"<contexto>\n{contexto}\n</contexto>\n\nPregunta: {pregunta}\n\n"
                       "Responde la pregunta con el contexto, citando los números de fragmento.",
        },
    ]
