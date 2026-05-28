FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY server/pyproject.toml .
RUN pip install --no-cache-dir pip -U && \
    pip install --no-cache-dir hatchling && \
    pip install --no-cache-dir -e .

COPY server/ ./server/
COPY proto/ ./proto/

ENV PYTHONPATH=/app
ENV PORT=8080

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

CMD ["uvicorn", "server.api.rest.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "4"]
