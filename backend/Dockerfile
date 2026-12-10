# Build context: repository root (see docker-compose.yml).
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PYTHONPATH=/app \
    PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.13.6
WORKDIR /app

# Runtime dependencies only (no training / dev extras).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-default-groups --no-install-project

COPY ml ./ml
COPY backend/app ./backend/app
COPY experiments/metrics ./experiments/metrics
# Model card + artifact: produced by scripts/train.py or scripts/download_model.py.
COPY models ./models

RUN useradd --create-home --uid 10001 phishguard \
    && mkdir -p /app/data && chown phishguard /app/data
USER phishguard

ENV PHISHGUARD_DATABASE_URL=sqlite:////app/data/phishguard.db
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4); sys.exit(0)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
