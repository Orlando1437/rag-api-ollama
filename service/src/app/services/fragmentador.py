"""Divide un texto en fragmentos para el RAG.

Un LLM no puede leer documentos enteros en cada pregunta, así que se guardan pedazos
y solo se le pasan los más parecidos a la pregunta. La regla:

1. Se respetan las secciones: cada título Markdown (`#`, `##`, ...) empieza un fragmento
   nuevo, y cada fragmento lleva delante el título de su sección (por ejemplo "Vacaciones").
   Así un fragmento trata un solo tema y su vector "sabe" de qué sección es.
2. Dentro de una sección se juntan párrafos hasta llegar a `tamano` caracteres.
   Un párrafo más largo se parte por oraciones (y, si hace falta, por palabras).
3. Cada fragmento empieza con las últimas oraciones COMPLETAS del anterior de la misma
   sección (`solape`), para no perder el contexto de una idea partida. Nunca media oración:
   un pedazo como "...en un mismo mes se descuentan" confunde a la búsqueda.
"""
import re

_PARRAFOS = re.compile(r"\n\s*\n")
_ORACIONES = re.compile(r"(?<=[.!?;:])\s+")
_TITULO = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")


def fragmentar(texto: str, tamano: int = 800, solape: int = 120) -> list[str]:
    if tamano < 50 or not 0 <= solape < tamano // 2:
        raise ValueError("Se necesita tamano >= 50 y 0 <= solape < tamano / 2")

    fragmentos: list[str] = []
    for ruta, parrafos in _secciones(texto):
        # El título va delante de cada fragmento y cuenta para el tamaño.
        prefijo = ruta[: tamano // 4]
        espacio = tamano - (len(prefijo) + 2 if prefijo else 0)
        for cuerpo in _juntar(parrafos, espacio, min(solape, espacio // 2 - 1)):
            fragmentos.append(f"{prefijo}\n\n{cuerpo}" if prefijo else cuerpo)

    if not fragmentos:
        # Un documento que solo tiene títulos: se guardan los títulos.
        titulos = [ruta for ruta, _ in _secciones(texto, incluir_vacias=True) if ruta]
        if titulos:
            fragmentos = _juntar(titulos, tamano, 0)
    return fragmentos


def _secciones(texto: str, incluir_vacias: bool = False) -> list[tuple[str, list[str]]]:
    """Agrupa los párrafos por sección: [(ruta de títulos, párrafos), ...]."""
    secciones: list[tuple[str, list[str]]] = []
    pila: list[tuple[int, str]] = []  # (nivel, título) de la sección actual y sus padres
    actuales: list[str] = []

    def cerrar():
        if actuales or incluir_vacias:
            # Solo el título más cercano: si cada fragmento repite el título largo del documento,
            # todos se parecen entre sí y la búsqueda distingue peor (medido con evals/).
            secciones.append((pila[-1][1] if pila else "", list(actuales)))
        actuales.clear()

    for parrafo in _parrafos(texto):
        titulo = _TITULO.match(parrafo)
        if titulo:
            cerrar()
            nivel = len(titulo.group(1))
            while pila and pila[-1][0] >= nivel:
                pila.pop()
            pila.append((nivel, titulo.group(2)))
        else:
            actuales.append(parrafo)
    cerrar()
    return secciones


def _juntar(parrafos: list[str], tamano: int, solape: int) -> list[str]:
    piezas: list[str] = []
    for parrafo in parrafos:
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
        # Un título pegado a su párrafo (sin línea en blanco) se separa.
        lineas = bloque.strip().split("\n")
        if len(lineas) > 1 and _TITULO.match(lineas[0].strip()):
            parrafos.append(lineas[0].strip())
            bloque = "\n".join(lineas[1:])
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
    """Las últimas oraciones completas que entran en `solape` caracteres ("" si ninguna entra)."""
    if solape <= 0:
        return ""
    oraciones = _ORACIONES.split(" ".join(texto.split()))
    cola: list[str] = []
    largo = 0
    for oracion in reversed(oraciones):
        extra = len(oracion) + (1 if cola else 0)
        if largo + extra > solape:
            break
        cola.insert(0, oracion)
        largo += extra
    if len(cola) == len(oraciones):
        return ""  # repetir el fragmento entero no aporta nada
    return " ".join(cola)
