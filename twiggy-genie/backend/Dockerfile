FROM python:3.13-slim

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/entrypoint.py ./entrypoint.py
COPY dataset/raw/extracted/twiggy_genie_v1 ./dataset/twiggy_genie_v1

RUN mkdir -p /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')" || exit 1

CMD ["sh", "-c", "python entrypoint.py && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
