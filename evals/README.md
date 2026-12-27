# Evaluación del RAG

¿Cómo saber si el RAG responde bien? No basta con probar dos o tres preguntas a mano. Aquí hay
**41 preguntas con su respuesta esperada** sobre 3 documentos ficticios (`ejemplos/`), un script que se las hace a la API real y mide varias
cosas por separado. Así se puede comparar modelos o ajustes **con números** en vez de "parece que va mejor".

## Qué se mide

| Métrica | Qué responde | Cómo se calcula |
|---|---|---|
| **Exactitud** | ¿Respondió bien? | La respuesta contiene el dato esperado (`claves` de `casos.json`, sin importar tildes) y tiene formato válido. En las preguntas sin respuesta, lo correcto es abstenerse. |
| **Recuperación** | ¿La búsqueda trajo el documento correcto? | El documento esperado está entre las fuentes. |
| **Citas válidas** | ¿Cita fragmentos que existen? | Hay al menos un `[n]` y todos corresponden a una fuente. Citar `[5]` con 3 fuentes es inventar. |
| **Formato válido** | ¿Se puede mostrar al usuario? | Máximo 800 caracteres y sin el razonamiento del modelo filtrado ("Okay, let's see..."). |
| **Abstención correcta** | ¿Dice "no sé" cuando el documento no lo dice? | Sobre las 9 preguntas sin respuesta (`N01`–`N09`). Cuenta como abstención si la **primera oración** dice que no encontró la información. Contestar algo ahí es una alucinación. |
| **Abstención indebida** | ¿Dice "no sé" de más? | Sobre las 32 preguntas que sí tienen respuesta. Más bajo es mejor. |
| **Fiel según el juez** | ¿Agregó datos que no están en las fuentes? | Opcional (`--juez`): otro modelo revisa la respuesta contra los fragmentos (*LLM como juez*). |
| **Tiempo p50 / p95** | ¿Cuánto tarda? | Mediana y percentil 95 de la llamada completa a la API. |

Se mide cada parte por separado para saber **qué** falla: si la recuperación es 100% pero la exactitud
baja, el problema está en el modelo o en el prompt, no en la búsqueda.

## Cómo correrlo

Con la API levantada (`docker compose up -d`) y desde la raíz del repo:

```powershell
service\.venv\Scripts\python evals\evaluar.py                       # con el modelo que tenga la API
service\.venv\Scripts\python evals\evaluar.py --juez qwen3:8b       # + LLM como juez
service\.venv\Scripts\python evals\evaluar.py --recalificar         # recalcula lo guardado, sin llamar a la API
```

Cada corrida se guarda en `evals/resultados/` y se regenera `evals/resultados/reporte.html`, que
compara todas las corridas y muestra cada respuesta con sus fuentes.

Para comparar modelos o ajustes, se cambian por variable de entorno y se vuelve a correr:

```powershell
$env:OLLAMA_MODELO_CHAT="qwen3:8b"; $env:BUSQUEDA_MARGEN_SIMILITUD="0.10"
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d api
service\.venv\Scripts\python evals\evaluar.py --etiqueta "margen 0.10"
```

Las pruebas de las métricas (sin API ni modelo): `service\.venv\Scripts\python -m pytest evals/tests`.

## Primera ronda: 24 preguntas, 2 documentos (25/12/2026, RTX 5060 Ti 16 GB, juez qwen3:8b)

Corridas guardadas en `resultados/24-casos/` (no entran al reporte, que compara solo corridas con las mismas preguntas).

| Modelo | Exactitud | Formato válido | Abstención correcta | Abstención indebida | Fiel (juez) | p50 | p95 |
|---|---|---|---|---|---|---|---|
| qwen3:0.6b (CPU) | 70.8% | 100% | 83.3% | 11.1% | – | 0.71 s | 1.32 s |
| qwen3:0.6b | 62.5–70.8% | 100% | 66.7–83.3% | 16.7–22.2% | 87–93% | 0.21 s | 0.37 s |
| qwen3:1.7b | 70.8–75.0% | 100% | 100% | 33.3–38.9% | 83–91% | 0.19 s | 0.42 s |
| qwen3:4b | **25.0%** | **8.3%** | 100% | 11.1–16.7% | 100% | 5.4 s | 15 s |
| qwen3:8b | 91.7% | 100% | 100% | 11.1% | 100% | 0.35 s | 0.81 s |
| **qwen3:8b + margen 0.10** | **95.8%** | 100% | 100% | 5.6% | 100% | 0.43 s | 0.93 s |

**Corridas repetidas (3 por configuración, sin juez):**

| Configuración | Corrida 1 | Corrida 2 | Corrida 3 |
|---|---|---|---|
| qwen3:8b, margen 0.05 | 91.7% | 91.7% | 91.7% |
| qwen3:8b, margen 0.10 | 95.8% | 95.8% | 95.8% |
| qwen3:0.6b, margen 0.05 | 70.8% | 75.0% | 70.8% |
| qwen3:0.6b, margen 0.10 | 70.8% | 83.3% | 87.5% |

Con eso el margen por defecto pasó a **0.10**: mejora a los dos modelos. qwen3:8b es estable (mismos
fallos en las 3 corridas); qwen3:0.6b varía bastante entre corridas.

Los rangos de la primera tabla son dos corridas del mismo modelo: con modelos pequeños el resultado cambia entre corridas
aunque la temperatura sea baja. Por eso conviene correr más de una vez antes de concluir.

## Segunda ronda: 41 preguntas, 3 documentos

Para no ajustar el sistema solo a las 24 preguntas originales se agregó un tercer documento
(`politica-de-gastos-y-viaticos.md`) y 17 preguntas: 10 sobre ese documento, 4 redactadas con otras
palabras que los documentos ("¿a qué hora salgo?", "¿puedo instalar Spotify?") y 3 sin respuesta.
qwen3:8b, margen 0.10, 3 corridas por fila:

| Cambio | Corrida 1 | Corrida 2 | Corrida 3 | Fallos |
|---|---|---|---|---|
| Fragmentador original, similitud mínima 0.6 | 92.7% | 90.2% | 90.2% | R03, V03, V05, V06 |
| Fragmentos por sección (con la ruta completa de títulos) | 87.8% | 87.8% | 87.8% | R03, V03, V07, V08, N08 |
| Fragmentos por sección (solo el título de la sección) | 65.9% | – | – | 14 fallos, casi todos "no encontré" |
| **+ similitud mínima 0.55** | **97.6%** | **97.6%** | **97.6%** | N08 |
| + regla extra en el prompt (descartada) | 92.7% | – | – | V05, V09, N08 |

qwen3:0.6b con la configuración final: 73.2%, 65.9% y 73.2%.

## Lo que se aprendió

1. **La recuperación no era el problema.** En todas las corridas trajo el documento correcto (100%).
   Las diferencias vienen del modelo.
2. **qwen3:4b no sirve tal como está.** Ignora `think: false` y devuelve su razonamiento en inglés
   (~2.000 caracteres) como respuesta, sin etiquetas `<think>` que se puedan quitar. La primera versión
   de las métricas le dio **91.7%** porque el dato correcto aparecía dentro de ese razonamiento: la
   métrica de *formato* se agregó por eso y su exactitud real bajó a 25%. Lección: una métrica que
   solo busca el dato se puede engañar, y el juez tampoco lo detectó (100% fiel: lo que dice es cierto,
   pero no es una respuesta).
3. **qwen3:1.7b se abstiene de más.** Nunca inventa (100% de abstención correcta), pero dice "no sé"
   en una de cada tres preguntas que sí tienen respuesta.
4. **qwen3:8b es el mejor y además rápido con GPU** (más rápido que el 4b, que gasta tiempo razonando).
5. **El filtro de margen era muy estricto.** Con `BUSQUEDA_MARGEN_SIMILITUD=0.05` se descartaba el
   fragmento con la respuesta de G05 (qué documento llevar para la garantía). Con 0.10 lo recupera.
   Con 0.15 no mejora más y entra contexto que no hace falta (el juez baja a 94%).
6. **R03 seguía fallando** ("¿Qué pasa si llego tarde tres veces?"). La causa no era el modelo sino la
   fragmentación: ver la segunda ronda.

7. **Las preguntas nuevas bajaron la nota de 95.8% a ~90%.** El sistema estaba ajustado a las primeras
   24 preguntas: por eso conviene agregar casos nuevos antes de celebrar.
8. **El fragmentador cortaba oraciones.** El solape copiaba los últimos 80 caracteres y un fragmento
   empezaba con *"…en un mismo mes se descuentan como medio día"*, sin la palabra "tardanzas". Además
   los títulos quedaban pegados al final de la sección anterior. Ahora cada sección es un fragmento,
   con su título delante, y el solape usa oraciones completas.
9. **Pero el cambio solo no subió la nota.** Lo que de verdad pesaba era la **similitud mínima 0.6**:
   con `nomic-embed-text` en español los puntajes se amontonan entre 0.58 y 0.65, y cualquier cambio en
   la forma de los fragmentos los empuja a un lado u otro del corte. Con 0.55 la búsqueda deja pasar
   los fragmentos correctos y qwen3:8b se encarga de decir "no lo encontré" cuando no sirven.
   Repetir el título largo del documento en cada fragmento empeoraba la búsqueda (todos se parecían).
10. **No todo cambio "lógico" ayuda.** Una regla en el prompt para el caso N08 empeoró otras tres
    preguntas. Sin la evaluación habría quedado puesta.
11. **También hubo que corregir la métrica**: una respuesta correcta que decía al final "no se menciona
    X" contaba como abstención. Por eso ahora solo se mira la primera oración.
12. **Queda N08**: "¿horario de atención de la tienda?" se responde con el horario de los trabajadores
    (tema parecido, no igual). Un re-ranking de fragmentos o un modelo más grande podrían resolverlo.

## Limitaciones

- 41 preguntas sobre 3 documentos cortos: sirve para comparar configuraciones, no para afirmar que el
  sistema acierta el 97.6% en cualquier documento. Cada pregunta vale 2.4%: un 99.9% no se puede medir
  con este tamaño, haría falta un conjunto mucho más grande.
- Las `claves` son coincidencias de texto: una respuesta correcta con otras palabras puede marcarse
  como incorrecta. Se revisan los fallos a mano en el reporte.
- El juez es otro modelo con sus propios errores, y aquí juzga a su mismo tamaño (qwen3:8b).
