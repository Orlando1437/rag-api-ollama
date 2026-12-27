"""Evalúa la calidad del RAG contra la API en ejecución (prueba de punta a punta).

Uso (desde la raíz del repo, con el venv del servicio):
    service/.venv/Scripts/python evals/evaluar.py                      # modelo que tenga la API
    service/.venv/Scripts/python evals/evaluar.py --juez qwen3:4b      # + LLM como juez
    service/.venv/Scripts/python evals/evaluar.py --etiqueta "margen 0.10"

Guarda el resultado en evals/resultados/ y regenera evals/resultados/reporte.html con todas las corridas.
Para comparar modelos: cambiar OLLAMA_MODELO_CHAT en .env, `docker compose up -d rag-api` y volver a correr.
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
import metricas  # noqa: E402
import reporte  # noqa: E402
from juez import juzgar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
CARPETA_RESULTADOS = Path(__file__).parent / "resultados"


def preparar_documentos(api: httpx.Client, nombres: list[str]) -> list[int]:
    """Deja cargados y activos los documentos de ejemplo; devuelve sus ids.

    Las preguntas se limitan a estos documentos, así otros archivos cargados no alteran la evaluación.
    """
    ids = []
    for nombre in nombres:
        r = api.get("/api/documentos", params={"buscar": nombre, "limit": 50})
        r.raise_for_status()
        doc = next((d for d in r.json()["data"]["items"] if d["nombre"] == nombre), None)
        if doc is None:
            ruta = RAIZ / "ejemplos" / nombre
            r = api.post("/api/documentos", files={"archivo": (nombre, ruta.read_bytes(), "text/markdown")})
            r.raise_for_status()
            doc = r.json()["data"]
            print(f"  cargado {nombre} (id {doc['id']})")
        elif doc["estado"] != "ACTIVO":
            api.patch(f"/api/documentos/{doc['id']}/estado", json={"estado": "ACTIVO"}).raise_for_status()
            print(f"  reactivado {nombre} (id {doc['id']})")
        ids.append(doc["id"])
    return ids


def correr(args) -> dict:
    datos = json.loads(Path(args.casos).read_text(encoding="utf-8"))
    casos = datos["casos"]
    api = httpx.Client(base_url=args.api, timeout=300)
    ollama = httpx.Client(base_url=args.ollama, timeout=300) if args.juez else None

    print(f"Preparando documentos en {args.api} ...")
    ids = preparar_documentos(api, datos["documentos"])

    filas, modelo, pendientes_juez = [], None, []
    # Una pregunta de calentamiento: la primera llamada carga el modelo en memoria y no debe contar.
    api.post("/api/preguntas", json={"pregunta": casos[0]["pregunta"], "documentos": ids})
    for i, caso in enumerate(casos, 1):
        fila = {"id": caso["id"], "tipo": caso["tipo"], "pregunta": caso["pregunta"]}
        inicio = time.perf_counter()
        try:
            r = api.post("/api/preguntas", json={"pregunta": caso["pregunta"], "documentos": ids})
            r.raise_for_status()
            resultado = r.json()["data"]
        except httpx.HTTPError as e:
            fila.update(error=str(e), correcto=False, abstuvo=False, recuperacion=None, citas=None, segundos=None)
            filas.append(fila)
            print(f"  [{i:2}/{len(casos)}] {caso['id']} ERROR {e}")
            continue
        fila["segundos"] = round(time.perf_counter() - inicio, 3)
        modelo = modelo or resultado.get("modelo")
        fila["respuesta"] = resultado["respuesta"]
        fila["fuentes"] = [{"numero": f["numero"], "documento": f["documento"], "similitud": f["similitud"]}
                           for f in resultado["fuentes"]]
        fila.update(metricas.calificar(caso, resultado))
        if caso["tipo"] == "respondible" and not fila["abstuvo"]:
            pendientes_juez.append((fila, resultado["fuentes"]))

        marca = "OK " if fila["correcto"] else "MAL"
        print(f"  [{i:2}/{len(casos)}] {caso['id']} {marca} {fila['segundos']:6.2f}s  {caso['pregunta']}")
        filas.append(fila)

    # El juez va al final y no entre pregunta y pregunta: si es otro modelo, cargarlo en la GPU
    # sacaría al modelo evaluado y su recarga se sumaría al tiempo de respuesta medido.
    if ollama and pendientes_juez:
        print(f"Juez ({args.juez}) revisando {len(pendientes_juez)} respuestas ...")
        for fila, fuentes in pendientes_juez:
            veredicto = juzgar(ollama, args.juez, fila["pregunta"], fila["respuesta"], fuentes)
            fila["juez_fiel"], fila["juez_motivo"] = veredicto["fiel"], veredicto["motivo"]

    return {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelo": modelo or "desconocido",
        "etiqueta": args.etiqueta or "",
        "juez": args.juez,
        "resumen": metricas.resumir(filas),
        "filas": filas,
    }


def imprimir_resumen(corrida: dict) -> None:
    r = corrida["resumen"]

    def pct(v):
        return "  -  " if v is None else f"{v * 100:5.1f}%"

    print(f"\nModelo: {corrida['modelo']}  {corrida['etiqueta']}")
    print(f"  Exactitud total ........... {pct(r['exactitud'])}  ({r['casos']} casos)")
    print(f"  Exactitud (con respuesta) . {pct(r['exactitud_respondibles'])}")
    print(f"  Recuperación del documento  {pct(r['recuperacion'])}")
    print(f"  Citas válidas ............. {pct(r['citas_validas'])}")
    print(f"  Formato válido ............ {pct(r.get('formato_valido'))}")
    print(f"  Abstención correcta ....... {pct(r['abstencion_correcta'])}")
    print(f"  Abstención indebida ....... {pct(r['abstencion_indebida'])}  (más bajo es mejor)")
    if corrida["juez"]:
        print(f"  Fiel según el juez ........ {pct(r['juez_fiel'])}  (juez: {corrida['juez']})")
    print(f"  Tiempo p50 / p95 .......... {r['segundos_p50']} s / {r['segundos_p95']} s")
    fallos = [f for f in corrida["filas"] if not f["correcto"]]
    if fallos:
        print("\nFallos:")
        for f in fallos:
            print(f"  {f['id']}: {f['pregunta']}\n      → {(f.get('respuesta') or f.get('error', ''))[:160]}")


def recalificar(ruta_casos: str) -> None:
    """Vuelve a calificar las corridas guardadas con las métricas actuales, sin llamar a la API.

    Útil al corregir una clave de casos.json o agregar una métrica: no hace falta repetir las preguntas.
    """
    casos = {c["id"]: c for c in json.loads(Path(ruta_casos).read_text(encoding="utf-8"))["casos"]}
    for ruta in sorted(CARPETA_RESULTADOS.glob("*.json")):
        corrida = json.loads(ruta.read_text(encoding="utf-8"))
        for fila in corrida["filas"]:
            if not fila.get("error"):
                fila.update(metricas.calificar(casos[fila["id"]], fila))
        corrida["resumen"] = metricas.resumir(corrida["filas"])
        ruta.write_text(json.dumps(corrida, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        print(f"  {ruta.name}: exactitud {corrida['resumen']['exactitud']}")
    reporte.generar(CARPETA_RESULTADOS)


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluación del RAG contra la API en ejecución")
    p.add_argument("--api", default="http://localhost:8020")
    p.add_argument("--ollama", default="http://localhost:11435", help="Ollama para el juez")
    p.add_argument("--juez", help="Modelo de Ollama que actúa como juez (ej. qwen3:4b)")
    p.add_argument("--etiqueta", help="Nota libre para identificar la corrida")
    p.add_argument("--casos", default=str(Path(__file__).parent / "casos.json"))
    p.add_argument("--recalificar", action="store_true",
                   help="Recalcula las métricas de las corridas guardadas sin llamar a la API")
    args = p.parse_args()

    if args.recalificar:
        recalificar(args.casos)
        return

    corrida = correr(args)
    imprimir_resumen(corrida)

    CARPETA_RESULTADOS.mkdir(exist_ok=True)
    nombre = f"{datetime.now():%Y%m%d-%H%M%S}_{corrida['modelo'].replace(':', '-')}.json"
    (CARPETA_RESULTADOS / nombre).write_text(json.dumps(corrida, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    html = reporte.generar(CARPETA_RESULTADOS)
    print(f"\nGuardado: evals/resultados/{nombre}\nReporte:  {html.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
