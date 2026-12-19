# Strategic Research OS (SR-OS v4.2) — Universal Full-Stack Container
# Works out of the box on Hugging Face Spaces (7860), Railway ($PORT), Render ($PORT), Fly.io & VPS.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SROS_CLOUD_MODE=1 \
    SROS_V4_HOST=0.0.0.0 \
    SROS_DB_PATH=/data/sros_v4.db \
    SROS_LIBRARY_DIR=/data/source-library \
    SROS_UPLOAD_DIR=/data/uploads \
    SROS_SOURCE_SCHEDULER=1 \
    PORT=7860

WORKDIR /app

# Install Python dependencies first for optimal Docker layer caching
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy backend (including pre-built 9,290-edge sros_v4.db) and frontend SPA
COPY backend /app/backend
COPY frontend /app/frontend

# Ensure writable runtime directories for non-root cloud runtimes (e.g. Hugging Face Spaces UID 1000)
RUN mkdir -p /app/backend/uploads /app/release /data && \
    chmod -R 777 /app/backend/db /app/backend/uploads /app/release /data

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"7860\")}/api/v4/health', timeout=3)"

CMD ["sh", "-c", "test -n \"$SROS_ACCESS_CODE\" || { echo 'Set SROS_ACCESS_CODE before starting the cloud container'; exit 1; }; exec uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
