# rag-api-ollama

API RAG (preguntas sobre documentos) con LLM local. Proyecto de portafolio personal: datos de ejemplo ficticios, nada de Deltron.
FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16/pgvector + Ollama (qwen3:0.6b, nomic-embed-text).

## Estructura (misma convención que kta_yl / APIs del usuario)
- `service/src/app/`: `core/` (config os.getenv, database, responses ok/problema), `clients/ollama.py`, `dependencies/` (get_db, get_ollama),
  `exceptions/` (base + documentos + llm + handlers), `models/`, `schemas/`, `routers/`, `services/`, `utils/pagination.py`. Sin `__init__.py`.
- Rutas `/api/<recurso>` sin versión; endpoints `def` síncronos; sin DELETE (documentos se anulan con `PATCH /{id}/estado`).
- Éxito `{success, message, data}`. Errores **RFC 9457** (`core/responses.problema`): `type` = `ERRORES_URL_BASE#<codigo>`,
  + extensiones `success/message/data`. Cada excepción define `http_status`, `codigo`, `titulo` como atributos de clase.
  Todo código nuevo de error → agregar su sección en `docs/errores.md` (el anchor es el `codigo`).
- Textos para el usuario en español con tildes; identificadores sin tildes.

## RAG
- `documento_service.crear`: valida → SHA-256 (duplicados) → extractor → fragmentador → embeddings en lotes de 32 → una transacción.
- `pregunta_service.buscar_fragmentos`: `cosine_distance` + índice HNSW; filtros `BUSQUEDA_MIN_SIMILITUD` (0.6) y `BUSQUEDA_MARGEN_SIMILITUD` (0.05).
  Sin fuentes → `SIN_INFORMACION` sin llamar al LLM.
- Prefijos de nomic: `search_document:` / `search_query:`. `EMBEDDING_DIMENSIONES=768` está fijo en la migración.
- El índice HNSW está declarado en el modelo y en la migración (si no, `alembic check` lo quiere borrar).

## Docker (puertos elegidos con la skill puertos-docker: 5432 = kta_yl-db, 11434 = av_ollama)
- `docker compose up -d --build` → `rag-api` :8020, `rag-db` :5433, `rag-ollama` :11435. `.env` raíz = DB_*.
- Modelos: `docker exec rag-ollama ollama pull nomic-embed-text` y `qwen3:0.6b`.

## Pruebas (desde service/src, venv en service/.venv)
- Base `rag_api_test` (crear una vez: `docker exec rag-db psql -U rag -d rag_api -c "create database rag_api_test"`).
- `..\.venv\Scripts\python -m pytest` · `..\.venv\Scripts\python -m pyflakes app migraciones tests` · `alembic check`.
- Ollama simulado en `tests/conftest.py` (`OllamaSimulado`, embeddings por hash de palabras); conftest fuerza
  `BUSQUEDA_MIN_SIMILITUD=0.2`, `BUSQUEDA_MARGEN_SIMILITUD=1`, `FRAGMENTO_TAMANO=300` antes de importar la app.
