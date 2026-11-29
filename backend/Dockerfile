FROM python:3.12.16-alpine3.24@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 AS builder

WORKDIR /app

RUN apk upgrade --no-cache

RUN pip install --no-cache-dir uv==0.13.9

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.12.16-alpine3.24@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89 AS runtime

WORKDIR /app

RUN apk upgrade --no-cache

RUN addgroup -g 10001 appgroup && \
    adduser -D -H -u 10001 -G appgroup -s /sbin/nologin appuser

COPY --from=builder /app/.venv /app/.venv

COPY src/ /app/src/
COPY alembic/ /app/alembic/
COPY alembic.ini /app/alembic.ini
COPY scripts/ /app/scripts/

RUN mkdir -p /app/uploads && chown appuser:appgroup /app/uploads

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH="/app"

USER appuser

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=2)" || exit 1

EXPOSE 8000

CMD ["sh", "-c", "exec granian --interface asgi src.main:app --host 0.0.0.0 --port 8000 --workers ${WORKERS:-1} --runtime-threads ${THREADS:-4} --http1-pipeline-flush"]
