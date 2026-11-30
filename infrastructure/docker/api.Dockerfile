FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY services/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/api/karma ./karma
COPY infrastructure/migrations ./migrations
COPY infrastructure/alembic.ini ./alembic.ini
COPY --chmod=755 infrastructure/docker/start-render.sh ./start-render.sh
RUN useradd --uid 10001 --create-home karma
USER karma
CMD ["uvicorn", "karma.main:app", "--host", "0.0.0.0", "--port", "8000"]
