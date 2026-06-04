FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first (better layer caching).
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Application code.
COPY backend  ./backend
COPY ml_model ./ml_model
COPY frontend ./frontend

# SQLite db lives here; make sure the dir exists.
RUN mkdir -p /app/data

# Train the diabetes model at build time so the image ships with artifacts.
RUN python ml_model/train_model.py || echo "[build] training skipped"

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
