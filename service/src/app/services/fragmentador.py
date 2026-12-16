"""Divide un texto en fragmentos para el RAG.

Un LLM no puede leer documentos enteros en cada pregunta, así que se guardan pedazos
y solo se le pasan los más parecidos a la pregunta. La regla:

1. Se respetan los párrafos: se juntan párrafos hasta llegar a `tamano` caracteres.
2. Un párrafo más largo que `tamano` se parte por oraciones (y, si hace falta, por palabras).
3. Cada fragmento empieza con el final del anterior (`solape`), para no perder el
   contexto de una idea que quedó partida entre dos fragmentos.
"""
import re

_PARRAFOS = re.compile(r"\n\s*\n")
_ORACIONES = re.compile(r"(?<=[.!?;:])\s+")


def fragmentar(texto: str, tamano: int = 800, solape: int = 120) -> list[str]:
    if tamano < 50 or not 0 <= solape < tamano // 2:
        raise ValueError("Se necesita tamano >= 50 y 0 <= solape < tamano / 2")

    piezas: list[str] = []
    for parrafo in _parrafos(texto):
        piezas.extend([parrafo] if len(parrafo) <= tamano else _partir(parrafo, tamano))

    fragmentos: list[str] = []
    actual = ""
    for pieza in piezas:
        if not actual:
            actual = pieza
        elif len(actual) + 2 + len(pieza) <= tamano:
            actual = f"{actual}\n\n{pieza}"
        else:
            fragmentos.append(actual)
            cola = _cola(actual, solape)
            actual = f"{cola} {pieza}" if cola and len(cola) + 1 + len(pieza) <= tamano else pieza
    if actual:
        fragmentos.append(actual)
    return fragmentos


def _parrafos(texto: str) -> list[str]:
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    parrafos = []
    for bloque in _PARRAFOS.split(texto):
        # Dentro de un párrafo, los saltos de línea sueltos (típicos de los PDF) son espacios.
        limpio = " ".join(bloque.split())
        if limpio:
            parrafos.append(limpio)
    return parrafos


def _partir(parrafo: str, tamano: int) -> list[str]:
    """Parte un párrafo largo en piezas de hasta `tamano`, cortando entre oraciones o palabras."""
    piezas: list[str] = []
    actual = ""
    for unidad in _unidades(parrafo, tamano):
        if actual and len(actual) + 1 + len(unidad) > tamano:
            piezas.append(actual)
            actual = unidad
        else:
            actual = f"{actual} {unidad}" if actual else unidad
    if actual:
        piezas.append(actual)
    return piezas


def _unidades(parrafo: str, tamano: int):
    for oracion in _ORACIONES.split(parrafo):
        if len(oracion) <= tamano:
            yield oracion
            continue
        for palabra in oracion.split():
            # Una "palabra" gigante (por ejemplo una URL) se corta a la fuerza.
            for i in range(0, len(palabra), tamano):
                yield palabra[i:i + tamano]


def _cola(texto: str, solape: int) -> str:
    """Los últimos `solape` caracteres, empezando en una palabra completa."""
    if solape == 0 or len(texto) <= solape:
        return ""
    cola = texto[-solape:]
    espacio = cola.find(" ")
    return cola[espacio + 1:].strip() if espacio != -1 else cola.strip()
