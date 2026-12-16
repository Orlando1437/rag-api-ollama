# 🧠 rag-api-ollama

[![CI](https://github.com/Orlando1437/rag-api-ollama/actions/workflows/ci.yml/badge.svg)](https://github.com/Orlando1437/rag-api-ollama/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-LLM%20local-000000?logo=ollama&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

API para **hacer preguntas sobre tus documentos** con un **LLM que corre en tu propia PC** (RAG: *Retrieval-Augmented Generation*). Subes un reglamento, un manual o una política, preguntas en lenguaje natural, y responde **citando de qué documento sacó cada dato**. Ningún texto sale a servicios externos.

> *Ask questions about your own documents using a local LLM (RAG). FastAPI + PostgreSQL/pgvector + Ollama, with source citations and RFC 9457 errors.*

```text
POST /api/preguntas   { "pregunta": "¿Cuánto dura la garantía de una laptop?" }

→ "La garantía de una laptop tiene 12 meses de duración contados desde la fecha de la factura [1]."
   fuentes: [1] politica-de-garantias.md (fragmento 0, similitud 0.76)
```

---

## ✨ Qué hace

- **Carga documentos** `.txt`, `.md` y `.pdf`: extrae el texto, lo divide en fragmentos y guarda el *embedding* (vector de significado) de cada uno en PostgreSQL con **pgvector**.
- **Responde preguntas**: busca los fragmentos más parecidos (distancia coseno con índice **HNSW**) y el LLM responde usando **solo** esos fragmentos, citando `[1]`, `[2]`…
- **No inventa**: si ningún fragmento se parece lo suficiente, responde que no encontró la información **sin llamar al modelo**.
- **Errores estándar RFC 9457** (`application/problem+json`) con mensajes claros: Ollama apagado, modelo no descargado, PDF escaneado sin texto, archivo duplicado… ([lista completa](docs/errores.md)).
- Documentos duplicados detectados por huella **SHA-256**. Nada se borra: los documentos se **anulan**.

## 🏗️ Cómo funciona

```mermaid
flowchart LR
    subgraph Carga
        A[Archivo .txt/.md/.pdf] --> B[Extraer texto] --> C[Fragmentar] --> D[Embeddings<br/>nomic-embed-text]
        D --> E[(PostgreSQL<br/>+ pgvector)]
    end
    subgraph Pregunta
        P[Pregunta] --> Q[Embedding] --> R[Buscar fragmentos<br/>más parecidos]
        E --> R
        R --> S{¿Parecido<br/>suficiente?}
        S -- no --> T[No encontré<br/>la información]
        S -- sí --> U[LLM local<br/>Qwen3 vía Ollama] --> V[Respuesta + fuentes]
    end
```

Explicación detallada (para entender cada decisión) en **[COMO-FUNCIONA.md](COMO-FUNCIONA.md)**.

## 🚀 Levantarlo con Docker

Necesitas [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```powershell
git clone https://github.com/Orlando1437/rag-api-ollama.git
cd rag-api-ollama
copy .env.example .env                       # cambia DB_PASSWORD
docker compose up -d --build                 # base + Ollama + API

# Descargar los modelos (una sola vez, ~800 MB)
docker exec rag-ollama ollama pull nomic-embed-text
docker exec rag-ollama ollama pull qwen3:0.6b
```

- API y documentación interactiva: **http://localhost:8020/docs**
- Estado: http://localhost:8020/health (base de datos, Ollama y modelos)

| Servicio | Contenedor | Puerto en tu PC |
|---|---|---|
| API (FastAPI) | `rag-api` | 8020 |
| PostgreSQL + pgvector | `rag-db` | 5433 |
| Ollama | `rag-ollama` | 11435 |

Los puertos se cambian en `.env` (`HOST_PORT`, `DB_PORT`, `OLLAMA_PORT`).

## 🧪 Pruébalo

En [`ejemplos/`](ejemplos/) hay dos documentos de una empresa ficticia:

```powershell
curl.exe -F "archivo=@ejemplos/reglamento-interno.md" http://localhost:8020/api/documentos
curl.exe -F "archivo=@ejemplos/politica-de-garantias.md" http://localhost:8020/api/documentos

curl.exe -X POST http://localhost:8020/api/preguntas -H "Content-Type: application/json" `
  -d '{\"pregunta\": \"¿Cuántos días de vacaciones tengo?\"}'
```

O desde **/docs**, con el botón *Try it out*.

## 📡 Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/documentos` | Cargar un documento (multipart, campo `archivo`). |
| `GET` | `/api/documentos` | Listar (paginado `limit`/`offset`, filtros `buscar` y `estado`). |
| `GET` | `/api/documentos/{id}` | Ver un documento. |
| `GET` | `/api/documentos/{id}/fragmentos` | Ver en qué fragmentos se dividió. |
| `PATCH` | `/api/documentos/{id}/estado` | Anular o reactivar (`ACTIVO` / `ANULADO`). |
| `POST` | `/api/preguntas` | Preguntar. Opcional: `documentos` (ids) y `max_fragmentos`. |
| `GET` | `/health` | Estado de la base, Ollama y los modelos. |

Respuestas exitosas: `{ "success": true, "message": "...", "data": ... }`.
Errores: [RFC 9457](docs/errores.md), por ejemplo:

```json
{
  "type": "https://github.com/Orlando1437/rag-api-ollama/blob/main/docs/errores.md#modelo-no-disponible",
  "title": "Modelo no descargado",
  "status": 503,
  "detail": "El modelo 'qwen3:0.6b' no está descargado en Ollama. Descárgalo con: ollama pull qwen3:0.6b",
  "instance": "/api/preguntas",
  "success": false,
  "message": "El modelo 'qwen3:0.6b' no está descargado en Ollama. Descárgalo con: ollama pull qwen3:0.6b",
  "data": { "modelo": "qwen3:0.6b" }
}
```

## 🤖 Sobre el modelo

Por defecto usa **`qwen3:0.6b`** (522 MB) para que funcione en cualquier PC, incluso sin tarjeta de video. Es un modelo muy pequeño: encuentra bien la información, pero a veces redacta de forma imprecisa. Para respuestas de mejor calidad cambia el modelo en `.env`, sin tocar código:

```env
OLLAMA_MODELO_CHAT=qwen3:4b      # ~2.5 GB, mucho mejor redacción
```

```powershell
docker exec rag-ollama ollama pull qwen3:4b
docker compose up -d api
```

## ⚙️ Configuración

Variables de `service/src/.env` (ver [`.env.example`](service/src/.env.example)):

| Variable | Por defecto | Para qué |
|---|---|---|
| `OLLAMA_MODELO_CHAT` | `qwen3:0.6b` | Modelo que redacta la respuesta. |
| `OLLAMA_MODELO_EMBEDDINGS` | `nomic-embed-text` | Modelo de embeddings (768 dimensiones). |
| `FRAGMENTO_TAMANO` / `FRAGMENTO_SOLAPE` | `500` / `80` | Tamaño de cada fragmento y cuánto se repite del anterior. |
| `BUSQUEDA_MAX_FRAGMENTOS` | `4` | Fragmentos que recibe el modelo como máximo. |
| `BUSQUEDA_MIN_SIMILITUD` | `0.6` | Similitud mínima para usar un fragmento. |
| `BUSQUEDA_MARGEN_SIMILITUD` | `0.05` | Descarta fragmentos que quedan muy por debajo del mejor. |
| `DOCUMENTOS_MAX_MB` | `5` | Tamaño máximo de archivo. |

## 🧱 Estructura

```text
service/src/
├── app/
│   ├── main.py          # FastAPI, CORS, manejadores de errores, routers, /health
│   ├── core/            # config (variables de entorno), base de datos, respuestas (ok / RFC 9457)
│   ├── clients/         # cliente HTTP de Ollama (embeddings y chat)
│   ├── dependencies/    # get_db, get_ollama (se reemplazan en las pruebas)
│   ├── exceptions/      # errores por dominio + manejadores RFC 9457
│   ├── models/          # documentos, fragmentos (columna vector de pgvector)
│   ├── schemas/         # entrada y salida (Pydantic)
│   ├── routers/         # documentos, preguntas
│   ├── services/        # extractor, fragmentador, prompts, documentos, preguntas (el RAG)
│   └── utils/           # paginación
├── migraciones/         # Alembic: extensión vector, tablas e índice HNSW
└── tests/               # 49 pruebas
```

## ✅ Pruebas

```powershell
cd service
py -m venv .venv
.venv\Scripts\pip install -r src\requirements-dev.txt
copy src\.env.example src\.env                     # pon la misma clave que en el .env de la raíz
docker exec rag-db psql -U rag -d rag_api -c "create database rag_api_test"   # una sola vez
cd src
..\.venv\Scripts\python -m pytest
```

- Corren contra una base real de PostgreSQL + pgvector (`rag_api_test`), aplicando las migraciones.
- **Ollama se simula** con embeddings calculados por conteo de palabras: la búsqueda por similitud funciona de verdad, pero sin descargar modelos. El cliente de Ollama se prueba aparte con respuestas HTTP simuladas (modelo no descargado, Ollama apagado, tiempo agotado…).
- En GitHub Actions corren con Python 3.12, 3.13 y 3.14, revisan que modelos y migraciones coincidan (`alembic check`) y construyen la imagen Docker.

## 🛠️ Stack

Python · FastAPI · SQLAlchemy 2.0 · Alembic · PostgreSQL 16 + pgvector · Ollama (Qwen3, nomic-embed-text) · httpx · pypdf · pytest · Docker · GitHub Actions

---

Hecho por **Jean Orlando Solis** · [GitHub](https://github.com/Orlando1437)
