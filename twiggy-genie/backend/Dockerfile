FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install Python dependencies first for layer caching
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source, startup initializer, and official competition dataset
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/entrypoint.py ./entrypoint.py
COPY dataset/raw/extracted/twiggy_genie_v1 ./dataset/twiggy_genie_v1

# Ensure persistent volume mount directory exists (SQLite WAL files live here)
RUN mkdir -p /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.getenv('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health')" || exit 1

# Dynamically align MCP_SERVER_URL with the platform-injected PORT (e.g. Render PORT=10000).
# Single worker is intentional for SQLite single-writer consistency.
CMD ["sh", "-c", "export PORT=${PORT:-8000} && export MCP_SERVER_URL=${MCP_SERVER_URL:-http://127.0.0.1:${PORT}/mcp} && python entrypoint.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
