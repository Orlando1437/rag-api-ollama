"""Métricas de evaluación del RAG. Funciones puras: no llaman a la API ni al modelo.

Se mide por separado cada parte del sistema, para saber QUÉ falla cuando algo sale mal:
- Recuperación: ¿la búsqueda trajo el documento correcto?
- Generación: ¿la respuesta tiene el dato correcto y cita fragmentos que existen?
- Abstención: ¿dice "no sé" cuando el documento no lo dice, y solo entonces?
"""
import re
import unicodedata

# Frases con las que el sistema se abstiene: la del servicio (sin fuentes, sin llamar al modelo)
# y la que el prompt le pide al modelo cuando el contexto no tiene la respuesta.
FRASES_ABSTENCION = (
    "no encontre informacion relacionada",
    "no encontre esa informacion",
    "no se menciona",
    "no se especific",
    "no esta especificad",
    "no se indica",
    "no menciona",
    "no contiene informacion",
    "no hay informacion",
)


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples, para comparar sin depender de la redacción."""
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return " ".join(sin_tildes.split())


def contiene_claves(respuesta: str, grupos: list[list[str]]) -> bool:
    """True si la respuesta tiene al menos una opción de cada grupo de claves."""
    texto = normalizar(respuesta)
    return all(any(normalizar(opcion) in texto for opcion in grupo) for grupo in grupos)


def es_abstencion(respuesta: str) -> bool:
    """El mensaje principal (la primera oración) es "no lo encontré".

    Solo la primera oración: "No se reembolsa [1]. Además, no se menciona X [2]." sí responde,
    aunque más adelante diga que algo no se menciona.
    """
    primera = re.split(r"(?<=[.!?])\s+", respuesta.strip(), maxsplit=1)[0]
    texto = normalizar(primera)
    return any(frase in texto for frase in FRASES_ABSTENCION)


# El prompt pide "uno o dos párrafos cortos". Una respuesta mucho más larga suele ser el
# razonamiento del modelo filtrado en la respuesta (le pasa a qwen3:4b, que ignora think=False).
MAX_CARACTERES = 800
INICIOS_RAZONAMIENTO = ("okay", "ok, let", "let's", "let me", "alright", "first, i", "the user")


def formato_valido(respuesta: str) -> bool:
    """La respuesta es apta para mostrarla al usuario: corta y sin el razonamiento del modelo."""
    texto = respuesta.strip()
    return len(texto) <= MAX_CARACTERES and not texto.lower().startswith(INICIOS_RAZONAMIENTO)


def documento_recuperado(fuentes: list[dict], documento: str) -> bool:
    """Recall de la búsqueda: el documento esperado está entre las fuentes usadas."""
    return any(f["documento"] == documento for f in fuentes)


def citas_validas(respuesta: str, fuentes: list[dict]) -> bool | None:
    """True si cita al menos un fragmento y todas las citas [n] existen entre las fuentes.

    None cuando no aplica (no hubo fuentes). Citar [5] con 3 fuentes es una alucinación de la cita.
    """
    if not fuentes:
        return None
    citas = {int(n) for n in re.findall(r"\[(\d+)\]", respuesta)}
    numeros = {f["numero"] for f in fuentes}
    return bool(citas) and citas <= numeros


def calificar(caso: dict, resultado: dict) -> dict:
    """Califica un caso a partir de lo que devolvió la API (respuesta y fuentes)."""
    respuesta = resultado.get("respuesta") or ""
    fuentes = resultado.get("fuentes") or []
    abstuvo = es_abstencion(respuesta)

    if caso["tipo"] == "sin_respuesta":
        # Lo correcto es abstenerse; contestar algo aquí es una alucinación.
        return {"correcto": abstuvo, "abstuvo": abstuvo, "recuperacion": None, "citas": None,
                "formato": formato_valido(respuesta)}

    formato = formato_valido(respuesta)
    # Tener el dato no basta: si viene enterrado en el razonamiento del modelo, no es una respuesta útil.
    correcto = not abstuvo and formato and contiene_claves(respuesta, caso["claves"])
    return {
        "correcto": correcto,
        "abstuvo": abstuvo,
        "formato": formato,
        "recuperacion": documento_recuperado(fuentes, caso["documento"]),
        "citas": None if abstuvo else citas_validas(respuesta, fuentes),
    }


def percentil(valores: list[float], p: float) -> float | None:
    """Percentil con interpolación lineal (p entre 0 y 100)."""
    if not valores:
        return None
    orden = sorted(valores)
    k = (len(orden) - 1) * p / 100
    piso = int(k)
    techo = min(piso + 1, len(orden) - 1)
    return round(orden[piso] + (orden[techo] - orden[piso]) * (k - piso), 3)


def _tasa(valores: list[bool | None]) -> float | None:
    utiles = [v for v in valores if v is not None]
    return round(sum(utiles) / len(utiles), 3) if utiles else None


def resumir(filas: list[dict]) -> dict:
    """Totales de una corrida. Cada fila trae 'tipo', 'segundos' y lo que devuelve calificar()."""
    respondibles = [f for f in filas if f["tipo"] == "respondible"]
    sin_respuesta = [f for f in filas if f["tipo"] == "sin_respuesta"]
    tiempos = [f["segundos"] for f in filas if f.get("segundos") is not None]
    return {
        "casos": len(filas),
        "exactitud": _tasa([f["correcto"] for f in filas]),
        "exactitud_respondibles": _tasa([f["correcto"] for f in respondibles]),
        "recuperacion": _tasa([f["recuperacion"] for f in respondibles]),
        "citas_validas": _tasa([f["citas"] for f in respondibles]),
        "formato_valido": _tasa([f.get("formato") for f in filas if not f.get("error")]),
        # Abstención correcta en preguntas sin respuesta, y "no sé" de más en las que sí la tienen.
        "abstencion_correcta": _tasa([f["abstuvo"] for f in sin_respuesta]),
        "abstencion_indebida": _tasa([f["abstuvo"] for f in respondibles]),
        "juez_fiel": _tasa([f.get("juez_fiel") for f in respondibles if not f["abstuvo"]]),
        "segundos_p50": percentil(tiempos, 50),
        "segundos_p95": percentil(tiempos, 95),
        "errores": sum(1 for f in filas if f.get("error")),
    }
