# PhishGuard AI

Веб-система, которая определяет, является ли текстовое сообщение (письмо, SMS, сообщение
мессенджера) фишинговым, оценивает уровень риска и объясняет решение. Курсовая работа,
тема 42: «Разработка системы выявления фишинговых сообщений с использованием методов
искусственного интеллекта».

- **Модель:** TF-IDF слов и символьных n-грамм + линейный SVM, калибровка Платта.
  Выбрана из пяти моделей по валидационной выборке.
- **Данные:** 31 143 сообщения из открытых корпусов (письма Champa и др., Zenodo; SMS Mishra
  и Soni, Mendeley Data); спам исключён, утечек между выборками нет.
- **Качество на отложенной тестовой выборке (4 673 сообщения):** F1 0,987, precision
  0,987, recall 0,986, PR-AUC 0,999 — подробности и ограничения в
  [`docs/ML_EXPERIMENTS.md`](docs/ML_EXPERIMENTS.md).
- **Объяснение:** точный вклад слов в решение модели, подсветка фрагментов, эвристические
  индикаторы (срочность, запрос паролей, подозрительные ссылки) отдельным слоем.
- **Конфиденциальность:** работает локально, текст по умолчанию не сохраняется и не
  передаётся сторонним сервисам, ссылки не открываются.

> Модель обучена на англоязычных сообщениях. Для русского текста система выдаёт
> предупреждение и средний уровень риска, индикаторы работают на русском и английском.

## Быстрый старт

Нужны [uv](https://docs.astral.sh/uv/) и Node.js ≥ 22.

```bash
git clone https://github.com/shinx719/phishguard-ai.git
cd phishguard-ai
uv sync
uv run python scripts/download_model.py        # модель из GitHub Release, с проверкой SHA-256
uv run python -m uvicorn app.main:app --app-dir backend --port 8000
```

Во втором терминале:

```bash
cd frontend && npm ci && npm run dev           # http://localhost:5173
```

Swagger UI: http://127.0.0.1:8000/docs. Вариант с Docker Compose, настройки и полное
воспроизведение обучения — [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Структура

| Путь | Содержимое |
|---|---|
| `ml/` | предобработка, признаки, индикаторы, метрики, инференс и объяснения |
| `scripts/` | загрузка и подготовка данных, обучение, загрузка модели |
| `backend/app/` | FastAPI: REST API `/api/v1`, SQLite через SQLAlchemy |
| `frontend/` | React + TypeScript + Vite + Tailwind: шесть страниц, светлая/тёмная тема |
| `experiments/` | метрики (JSON), рисунки и журналы экспериментов |
| `docs/` | проектная документация |
| `coursework/` | материалы пояснительной записки |

## Документация

Начать с [`docs/00_START_HERE.md`](docs/00_START_HERE.md). Основное:
[архитектура](docs/ARCHITECTURE.md) · [данные](docs/DATASETS.md) ·
[эксперименты](docs/ML_EXPERIMENTS.md) · [API](docs/API.md) · [тестирование](docs/TESTING.md) ·
[безопасность](docs/SECURITY.md) · [защита](docs/DEFENSE_GUIDE.md) ·
[журнал решений](docs/DECISIONS.md).

## Проверки

```bash
uv run pytest -q && uv run ruff check .
cd frontend && npm run lint && npm run typecheck && npm run test && npm run build
```

## Лицензия

Код — [MIT](LICENSE). Наборы данных распространяются на условиях их авторов (см.
[`docs/DATASETS.md`](docs/DATASETS.md)) и в репозиторий не входят.
