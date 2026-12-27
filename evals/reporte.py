"""Genera evals/resultados/reporte.html comparando todas las corridas guardadas (HTML sin dependencias)."""
import json
from html import escape
from pathlib import Path

METRICAS = [
    ("exactitud", "Exactitud total", True),
    ("exactitud_respondibles", "Exactitud (con respuesta)", True),
    ("recuperacion", "Recuperación del documento", True),
    ("citas_validas", "Citas válidas", True),
    ("formato_valido", "Formato válido", True),
    ("abstencion_correcta", "Abstención correcta", True),
    ("abstencion_indebida", "Abstención indebida", False),
    ("juez_fiel", "Fiel según el juez", True),
]

ESTILO = """
:root { color-scheme: light dark; --borde: #d0d7de; --ok: #1a7f37; --mal: #cf222e; --suave: #656d76; }
@media (prefers-color-scheme: dark) { :root { --borde: #3d444d; --ok: #3fb950; --mal: #f85149; --suave: #9198a1; } }
body { font-family: system-ui, sans-serif; max-width: 1100px; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0 2rem; font-size: .92rem; }
th, td { border: 1px solid var(--borde); padding: .4rem .6rem; text-align: left; vertical-align: top; }
th { background: color-mix(in srgb, var(--borde) 35%, transparent); }
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.mejor { font-weight: 700; color: var(--ok); }
.ok { color: var(--ok); font-weight: 600; } .mal { color: var(--mal); font-weight: 600; }
.suave { color: var(--suave); font-size: .85rem; }
details { margin: .5rem 0 1.5rem; } summary { cursor: pointer; font-weight: 600; }
"""


def _pct(v) -> str:
    return "–" if v is None else f"{v * 100:.1f}%"


def generar(carpeta: Path) -> Path:
    corridas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(carpeta.glob("*.json"))]
    partes = [f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Evaluación del RAG</title>"
              f"<style>{ESTILO}</style></head><body><h1>Evaluación del RAG</h1>"
              f"<p class='suave'>{len(corridas)} corridas. Cada corrida responde las mismas preguntas de "
              f"<code>evals/casos.json</code> contra la API.</p>"]

    if corridas:
        cabecera = "".join(f"<th>{escape(c['modelo'])}<br><span class='suave'>{escape(c['etiqueta'])} "
                           f"{escape(c['fecha'][:16].replace('T', ' '))}</span></th>" for c in corridas)
        filas = []
        for clave, nombre, mayor_es_mejor in METRICAS:
            valores = [c["resumen"].get(clave) for c in corridas]
            utiles = [v for v in valores if v is not None]
            mejor = (max(utiles) if mayor_es_mejor else min(utiles)) if len(utiles) > 1 else None
            celdas = "".join(f"<td class='num{' mejor' if v is not None and v == mejor else ''}'>{_pct(v)}</td>"
                             for v in valores)
            filas.append(f"<tr><td>{nombre}</td>{celdas}</tr>")
        for clave, nombre in (("segundos_p50", "Tiempo p50 (s)"), ("segundos_p95", "Tiempo p95 (s)")):
            celdas = "".join(f"<td class='num'>{c['resumen'].get(clave) or '–'}</td>" for c in corridas)
            filas.append(f"<tr><td>{nombre}</td>{celdas}</tr>")
        partes.append(f"<h2>Comparación</h2><table><tr><th>Métrica</th>{cabecera}</tr>{''.join(filas)}</table>")

        for c in reversed(corridas):
            detalle = []
            for f in c["filas"]:
                estado = "<span class='ok'>OK</span>" if f["correcto"] else "<span class='mal'>MAL</span>"
                fuentes = ", ".join(f"[{x['numero']}] {escape(x['documento'])} ({x['similitud']:.2f})"
                                    for x in f.get("fuentes", []))
                juez = f"<br><span class='suave'>Juez: {escape(f['juez_motivo'])}</span>" if f.get("juez_motivo") else ""
                texto = escape(f.get("respuesta") or f.get("error", ""))
                detalle.append(f"<tr><td>{f['id']}</td><td>{estado}</td><td>{escape(f['pregunta'])}</td>"
                               f"<td>{texto}{juez}<br><span class='suave'>{fuentes}</span></td>"
                               f"<td class='num'>{f.get('segundos') or '–'}</td></tr>")
            partes.append(f"<details><summary>{escape(c['modelo'])} {escape(c['etiqueta'])} · "
                          f"{escape(c['fecha'][:16].replace('T', ' '))} · exactitud {_pct(c['resumen']['exactitud'])}"
                          f"</summary><table><tr><th>Caso</th><th></th><th>Pregunta</th><th>Respuesta y fuentes</th>"
                          f"<th>s</th></tr>{''.join(detalle)}</table></details>")

    partes.append("</body></html>")
    destino = carpeta / "reporte.html"
    destino.write_text("".join(partes), encoding="utf-8", newline="\n")
    return destino
