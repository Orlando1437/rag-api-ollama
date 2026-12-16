FROM python:3.14-slim

WORKDIR /app
COPY src/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ .

# Sin permisos de administrador dentro del contenedor.
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
# Al arrancar se aplican las migraciones pendientes.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
