FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY streamlit_app.py .
COPY alembic ./alembic
COPY alembic.ini .
COPY scripts ./scripts
# Runs alembic upgrade head, then uvicorn on the platform-provided $PORT.
CMD ["python", "scripts/start_prod.py"]

