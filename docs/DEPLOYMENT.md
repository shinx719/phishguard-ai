# Запуск и развёртывание

## Требования

- Python 3.12 и [uv](https://docs.astral.sh/uv/) ≥ 0.9 (uv сам скачает Python 3.12).
- Node.js ≥ 22 и npm.
- Для варианта с Docker — Docker Engine с Compose v2.
- ≈ 1 ГБ свободного места (данные ~100 МБ, окружения, модель).

## Вариант 1. Локально (разработка, защита)

```bash
git clone https://github.com/shinx719/phishguard-ai.git
cd phishguard-ai
uv sync                                    # Python-зависимости
cd frontend && npm ci && cd ..             # зависимости интерфейса

# Модель: скачать опубликованную (быстро) ...
uv run python scripts/download_model.py
# ... или воспроизвести эксперимент полностью (~40 минут)
uv run python scripts/download_data.py
uv run python scripts/prepare_data.py
uv run python scripts/train.py
```

Запуск (два терминала):

```bash
uv run python -m uvicorn app.main:app --app-dir backend --port 8000   # API, Swagger: http://127.0.0.1:8000/docs
cd frontend && npm run dev                                   # UI: http://localhost:5173
```

Vite проксирует `/api` на `127.0.0.1:8000`, поэтому интерфейс открывается по адресу
`http://localhost:5173`. Если порт 8000 занят (например, сервисом WSL), запустите API на
другом порту и передайте адрес Vite: `PHISHGUARD_API_URL=http://127.0.0.1:8011 npm run dev`.

Если модели нет, API всё равно стартует: `/api/v1/health` вернёт `status: degraded` и
понятное сообщение, `/analyze` — ошибку 503 `model_unavailable`.

## Вариант 2. Docker Compose

```bash
uv run python scripts/download_model.py    # или train.py — образ копирует models/
docker compose up -d --build
# интерфейс: http://localhost:8080, API: http://localhost:8080/api/v1/health
docker compose down                         # остановить (история сохраняется в томе)
docker compose down -v                      # остановить и удалить историю
```

Состав:
- `backend` — Python 3.12-slim, `uv sync --frozen --no-default-groups` (без dev и train), uvicorn, healthcheck по
  `/api/v1/health`, SQLite в томе `phishguard-data`;
- `frontend` — сборка Vite в Node 22, раздача nginx; `/api` и `/docs` проксируются в backend.

Порт привязан к `127.0.0.1` — приложение не доступно из локальной сети (публичное
развёртывание не входит в объём работы).

## Настройки

Переменные окружения с префиксом `PHISHGUARD_` (см. `.env.example`): каталог модели,
каталог метрик, URL базы данных, CORS, лимиты текста и CSV.

## Проверка работоспособности

```bash
curl http://127.0.0.1:8000/api/v1/health
curl -X POST http://127.0.0.1:8000/api/v1/analyze -H "Content-Type: application/json" \
     -d '{"text":"Your account is suspended, verify your password now","save_to_history":false}'
```

## CI

`.github/workflows/ci.yml` на каждый push в `main` и pull request:
1. Python: `ruff check`, `ruff format --check`, `pytest`, `pip-audit`.
2. Frontend: `oxlint`, `tsc -b`, `vitest`, `vite build`, `npm audit`.
3. Docker: загрузка модели из релиза (с проверкой SHA-256), `docker compose build/up`,
   запрос `/health` и `/analyze` через nginx.
