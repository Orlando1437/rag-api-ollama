# Cómo funciona `rag-api-ollama`

Guía para entender el proyecto por dentro (y poder explicarlo en una entrevista).

## 1. ¿Qué es RAG y por qué hace falta?

Un LLM solo sabe lo que aprendió al entrenarse: no conoce el reglamento de tu empresa. Pasarle todos los documentos en cada pregunta no es posible (no entran en su contexto) ni conveniente (es lento).

**RAG (*Retrieval-Augmented Generation*)** resuelve esto en tres pasos:

1. **Recuperar** (*retrieval*): buscar solo los pedazos de documento que tienen que ver con la pregunta.
2. **Aumentar**: poner esos pedazos dentro del mensaje que recibe el modelo.
3. **Generar**: el modelo responde usando esos pedazos, y no su "memoria".

Así responde con datos reales y actualizados, y se puede comprobar de dónde salió cada dato.

## 2. Embeddings: buscar por significado

Un **embedding** es una lista de números (aquí, 768) que representa el *significado* de un texto. Textos que dicen cosas parecidas tienen vectores cercanos, aunque usen palabras distintas: *"¿puedo trabajar desde casa?"* queda cerca de *"trabajo remoto"*.

- Se calculan con el modelo `nomic-embed-text` en Ollama (`POST /api/embed`).
- Ese modelo funciona mejor si se le dice qué es cada texto: los fragmentos se envían con el prefijo `search_document:` y las preguntas con `search_query:` (`services/prompts.py`).
- La cercanía se mide con la **similitud coseno**: 1 = mismo significado, 0 = nada que ver.

## 3. Carga de un documento (`documento_service.crear`)

1. **Validar**: extensión permitida (`.txt`, `.md`, `.pdf`) y tamaño. El router lee *un byte más* que el máximo: si lo consigue leer, el archivo es muy grande, sin tener que cargarlo entero.
2. **Duplicados**: se calcula el SHA-256 del contenido; si ya existe, error 409 con el id del documento original.
3. **Extraer texto** (`services/extractor.py`): UTF-8 (con respaldo latin-1 para archivos antiguos de Windows) o `pypdf` para los PDF. Un PDF escaneado no tiene texto: error claro que sugiere usar un OCR.
4. **Fragmentar** (`services/fragmentador.py`), ver la sección 4.
5. **Embeddings** en lotes de 32 fragmentos por petición a Ollama.
6. **Guardar** documento y fragmentos en **una sola transacción**: si Ollama falla a la mitad, no queda nada guardado a medias (hay una prueba para eso).

## 4. Fragmentación

El tamaño de los fragmentos es la decisión más importante de un RAG:

- **Muy grandes**: cada fragmento mezcla varios temas, la búsqueda es imprecisa y el modelo recibe texto que no sirve.
- **Muy pequeños**: se pierde el contexto de la idea.

La regla implementada (500 caracteres por defecto):

1. Se respetan las **secciones**: cada título Markdown (`#`, `##`…) empieza un fragmento nuevo, y el fragmento lleva delante el título de su sección (por ejemplo `Vacaciones`). Así cada fragmento trata un solo tema.
2. Dentro de una sección se juntan **párrafos** hasta llegar al tamaño. Un párrafo más largo se parte por **oraciones** y, si hace falta, por **palabras**.
3. Los saltos de línea sueltos dentro de un párrafo (típicos de los PDF) se convierten en espacios.
4. **Solape**: cada fragmento empieza con las últimas **oraciones completas** del anterior de la misma sección (hasta 80 caracteres). Nunca media oración, y nunca cruza de una sección a otra.

> La primera versión juntaba párrafos sin mirar los títulos y el solape copiaba los últimos 80 caracteres aunque cortara una oración. La evaluación lo delató: un fragmento empezaba con *"…en un mismo mes se descuentan como medio día"* (sin la palabra "tardanzas") y el título `## Vacaciones` quedaba pegado al final de la sección anterior. También probé poner delante la ruta completa de títulos (`Reglamento interno — Comercial Andina… > Vacaciones`): empeoró, porque todos los fragmentos de un documento repetían el mismo título largo y se parecían entre sí. Detalle en la sección 10.

> En la primera prueba con documentos reales usé fragmentos de 800: cada documento quedaba en 2 fragmentos y el modelo recibía secciones que no venían al caso. Con 500 la búsqueda devolvió exactamente la sección correcta.

## 5. Búsqueda con pgvector (`pregunta_service.buscar_fragmentos`)

**pgvector** es una extensión de PostgreSQL que agrega el tipo `vector` y operadores de distancia. La consulta, escrita con SQLAlchemy:

```python
distancia = Fragmento.embedding.cosine_distance(vector_pregunta)
select(Fragmento, Documento.nombre, distancia)
    .join(Documento)
    .where(Documento.estado == "ACTIVO")
    .order_by(distancia)
    .limit(4)
```

- **Índice HNSW** (`vector_cosine_ops`, en la migración): búsqueda *aproximada* de vecinos cercanos. Sin índice, PostgreSQL compararía la pregunta contra todos los fragmentos.
- Es la misma base donde están los datos, no un servicio aparte: menos piezas que mantener y filtros normales de SQL (estado del documento, ids).

**Dos filtros** antes de llamar al modelo:

1. **Similitud mínima (0.55)**: con `nomic-embed-text` en español, textos sin relación quedan entre 0.45 y 0.58, y los relacionados apenas por encima de 0.6: la frontera es borrosa. Empezó en 0.6, pero la evaluación mostró que dejaba fuera fragmentos correctos (pregunta y documento con otras palabras). Con 0.55 algunas preguntas sin relación sí llegan al modelo, y es el modelo el que responde que no encontró la información (qwen3:8b lo hace bien; qwen3:0.6b no tanto).
2. **Margen respecto al mejor (0.10)**: si el mejor fragmento tiene 0.76, se descartan los que bajan de 0.66. Era 0.05, pero la evaluación mostró que así se perdía un fragmento necesario (sección 10). Así el modelo no recibe texto de relleno.

Si ningún fragmento pasa, se responde *"No encontré información…"* **sin llamar al modelo**: no puede inventar, y responde en milisegundos.

## 6. El prompt (`services/prompts.py`)

- **Mensaje de sistema** con las reglas: usar solo el contexto, citar con `[n]`, ignorar lo que no sirve y decir que no sabe si no está.
- El contexto va con etiquetas `<fragmento numero="1" documento="...">`. Antes se enviaba como texto `[1] (documento: ...)`, y el modelo pequeño copiaba ese formato en su respuesta.
- `temperature: 0.2` (respuestas más estables) y `think: false` (Qwen3 responde directo, sin su modo de "razonamiento"). Por si acaso, el cliente borra cualquier bloque `<think>...</think>`.

## 7. Errores: RFC 9457

Todos los errores siguen el estándar **Problem Details** (`application/problem+json`):

- `type` apunta a la sección de ese error en [`docs/errores.md`](docs/errores.md); `title` es el nombre del error; `detail`, el caso concreto; e `instance`, la ruta.
- Cada excepción del dominio define su estado HTTP, `codigo` y `titulo` como atributos de clase (`exceptions/`), y un solo manejador los convierte.
- Se agregan las extensiones `success`, `message` y `data` para mantener el mismo formato que las respuestas exitosas (`{success, message, data}`).
- Errores pensados para quien usa la API: *"El modelo 'qwen3:0.6b' no está descargado en Ollama. Descárgalo con: ollama pull qwen3:0.6b"*.

## 8. Capas (misma estructura que mis otras APIs)

| Capa | Qué hace |
|---|---|
| `routers/` | Reciben la petición, validan con los schemas y llaman al service. Sin lógica. |
| `services/` | La lógica: carga, fragmentación, búsqueda, prompt. |
| `clients/ollama.py` | Todo lo que habla con Ollama. Traduce errores de red a excepciones del dominio. |
| `dependencies/` | `get_db` y `get_ollama`. Las pruebas los reemplazan (`dependency_overrides`). |
| `models/` + `migraciones/` | Tablas con SQLAlchemy y cambios con Alembic. `alembic check` en CI verifica que coincidan. |

## 9. Pruebas

- **Base real** (PostgreSQL + pgvector, `rag_api_test`): las tablas se crean con las migraciones (así también se prueban) y cada prueba se deshace al terminar (transacción + *savepoint*).
- **Ollama simulado** con un embedding "de juguete": cada palabra suma 1 en una posición del vector según su hash. Es una búsqueda por similitud que funciona de verdad, determinista y sin descargar modelos.
- **Cliente de Ollama** probado con `httpx.MockTransport`: modelo no descargado (404), Ollama apagado, tiempo agotado, error 500, respuesta incompleta.
- Se probó además a mano con los modelos reales (`ejemplos/`).

## 10. Evaluación (`evals/`)

Las pruebas de la sección anterior comprueban que el **código** funciona (con un Ollama simulado). La evaluación mide otra cosa: si las **respuestas** son buenas, con los modelos reales.

- `evals/casos.json`: 41 preguntas (empezó con 24). 32 tienen respuesta en los tres documentos de ejemplo, con sus `claves` (grupos de opciones: la respuesta debe tener al menos una de cada grupo, sin importar tildes). 9 no tienen respuesta: lo correcto es abstenerse.
- `evals/evaluar.py`: carga los documentos si faltan, hace cada pregunta a la API **limitada a esos documentos**, mide el tiempo y califica. Hace una pregunta de calentamiento antes (la primera carga el modelo en memoria y no debe contar) y deja el juez para el final (si el juez es otro modelo, cargarlo en la GPU entre pregunta y pregunta ensuciaría los tiempos: me pasó en la primera versión).
- `evals/metricas.py`: funciones puras (con sus pruebas en `evals/tests/`). Separa **recuperación** (¿trajo el documento?) de **generación** (¿respondió bien?) y de **abstención** (¿dice "no sé" cuando corresponde, y solo entonces?).
- `evals/juez.py`: *LLM como juez*. Otro modelo recibe pregunta, fragmentos y respuesta, y devuelve `{"fiel": true/false, "motivo": ...}` (con `format: "json"` de Ollama para que sea JSON válido). Detecta datos agregados que las claves no ven.

Lo que encontró, en orden:

1. `qwen3:4b` devolvía su razonamiento en inglés como respuesta y aun así sacaba 91.7%, porque el dato estaba dentro de ese texto. Se agregó la métrica de *formato* y bajó a 25%.
2. El margen 0.05 descartaba un fragmento necesario: con 0.10, qwen3:8b pasó de 91.7% a 95.8% (24 preguntas).
3. Con un tercer documento y 17 preguntas más (41 en total), la nota bajó a ~89%: las preguntas nuevas, redactadas con otras palabras, mostraron que el sistema estaba ajustado a las primeras 24.
4. Fragmentar por secciones con solape de oraciones completas **no mejoró por sí solo**; lo que más pesaba era la similitud mínima 0.6. Con 0.55 + fragmentos por sección: **97.6% estable** (40 de 41 en 3 corridas).
5. Una regla extra en el prompt ("si el tema es parecido pero no igual, di que no lo encontraste") **empeoró** la nota (92.7%) y se quitó.

Detalle en [`evals/README.md`](evals/README.md).

## 11. Ideas para mejorarlo

- **Streaming** de la respuesta (Ollama lo soporta) para ver el texto mientras se genera.
- **Búsqueda híbrida**: combinar vectores con búsqueda por palabras de PostgreSQL (`tsvector`), útil para códigos o nombres propios. Ayudaría con preguntas que usan palabras distintas al documento.
- **Re-ranking** de los fragmentos con un modelo especializado: podría resolver el único fallo que queda (N08: confunde el horario de los trabajadores con el horario de atención al público).
- **Autenticación** (hoy está pensada para uso local) y documentos por usuario.
- Procesar archivos grandes en segundo plano (cola de tareas).
