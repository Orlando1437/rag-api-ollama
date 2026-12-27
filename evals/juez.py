"""LLM como juez: un segundo modelo revisa si la respuesta está respaldada por las fuentes.

Las claves de casos.json comprueban que el dato correcto aparezca, pero no detectan si el modelo
agregó cosas que no están en los documentos. El juez revisa eso ("fidelidad"). Es una opinión de
otro modelo, no una verdad: conviene usar uno más grande que el que se evalúa y revisar sus
"motivos" a mano de vez en cuando.
"""
import json

import httpx

SISTEMA_JUEZ = """Eres un revisor estricto. Recibes una pregunta, unos fragmentos de documentos y una respuesta.
Decide si TODO lo que afirma la respuesta está respaldado por los fragmentos (no importa el estilo,
solo que no invente datos). Responde solo con JSON: {"fiel": true o false, "motivo": "una oración"}."""


def juzgar(cliente: httpx.Client, modelo: str, pregunta: str, respuesta: str, fuentes: list[dict]) -> dict:
    fragmentos = "\n".join(f"[{f['numero']}] {f['texto']}" for f in fuentes)
    cuerpo = {
        "model": modelo,
        "stream": False,
        "think": False,
        "format": "json",  # Ollama obliga al modelo a devolver JSON válido
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": SISTEMA_JUEZ},
            {"role": "user", "content": f"Pregunta: {pregunta}\n\nFragmentos:\n{fragmentos}\n\nRespuesta:\n{respuesta}"},
        ],
    }
    r = cliente.post("/api/chat", json=cuerpo)
    r.raise_for_status()
    try:
        veredicto = json.loads(r.json()["message"]["content"])
        return {"fiel": bool(veredicto.get("fiel")), "motivo": str(veredicto.get("motivo", ""))[:300]}
    except (KeyError, ValueError):
        return {"fiel": None, "motivo": "El juez no devolvió un JSON válido."}
