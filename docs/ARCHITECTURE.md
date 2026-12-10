# Архитектура

## 1. Компоненты

```mermaid
flowchart LR
    user([Пользователь]) --> ui

    subgraph Frontend["Frontend — React + TypeScript (frontend/)"]
        ui[Страницы: обзор, анализ, история,<br/>статистика, модель, о проекте]
    end

    subgraph Backend["Backend — FastAPI (backend/app)"]
        api[REST API /api/v1]
        svc[Формирование ответа:<br/>объяснение, рекомендации]
        hist[(SQLite: история,<br/>версии модели, настройки)]
    end

    subgraph ML["Пакет ml/ — общий для обучения и API"]
        pre[preprocessing<br/>нормализация текста]
        feat[features<br/>TF-IDF слов и символов]
        ind[features.indicators<br/>эвристические индикаторы]
        inf[inference.detector<br/>модель + калибровка + объяснение]
    end

    subgraph Offline["Обучение (офлайн, scripts/)"]
        dl[download_data.py] --> prep[prepare_data.py] --> train[train.py]
    end

    ui -- "fetch JSON" --> api
    api --> inf
    inf --> pre --> feat
    inf --> ind
    api --> svc
    api --> hist
    train -- "models/phishguard_model.joblib<br/>models/model_card.json" --> inf
    train -- "experiments/metrics/*.json" --> api
```

**Ключевой принцип — одна реализация.** Предобработка, признаки, индикаторы и инференс
находятся в пакете `ml/` и используются как скриптом обучения, так и API. Backend не содержит
собственной логики анализа текста (D-002).

**Обучение отделено от использования.** `scripts/train.py` запускается вручную и сохраняет
артефакт; backend при старте только загружает его (один раз, в `lifespan`), проверив SHA-256
по `model_card.json`. Повторное обучение при запуске приложения не требуется.

## 2. Модули

| Модуль | Ответственность |
|---|---|
| `ml/preprocessing/text.py` | Очистка HTML, Unicode NFKC, поиск ссылок и e-mail, нормализация, эвристика языка |
| `ml/features/pipeline.py` | `FeatureUnion`: TF-IDF слов (1–2-граммы) + символьные 3–5-граммы (+ опционально статистики) |
| `ml/features/stats.py` | Числовые признаки сообщения (длина, ссылки, доля заглавных, «!») |
| `ml/features/urls.py` | Статический анализ URL: сокращатели, IP, punycode, подозрительные зоны, `@` |
| `ml/features/indicators.py` | Эвристические индикаторы на EN/RU со смещениями для подсветки |
| `ml/training/dataset.py` | Загрузка корпусов, очистка, дедупликация, групповое разбиение, отчёт об утечках |
| `ml/training/models.py` | Кандидаты: MNB, CNB, Logistic Regression, LinearSVC, Random Forest + сетки |
| `ml/evaluation/metrics.py` | Метрики, выбор порогов риска |
| `ml/evaluation/plots.py` | Графики для отчёта |
| `ml/inference/explain.py` | Точный вклад признаков линейной модели |
| `ml/inference/detector.py` | Загрузка артефакта с проверкой хэша, анализ одного сообщения |
| `backend/app/main.py` | Фабрика приложения, lifespan, CORS, ограничение размера запроса |
| `backend/app/routers/*` | Эндпоинты (`docs/API.md`) |
| `backend/app/services/analysis.py` | Текст объяснения, рекомендации, редактирование данных перед сохранением |
| `backend/app/db.py` | ORM-модели и подключение SQLite |
| `frontend/src/pages/*` | Шесть страниц интерфейса + карточка записи истории |
| `frontend/src/components/AnalysisResultView.tsx` | Вердикт, шкала риска, текст с пометками, вклад признаков, индикаторы |

## 3. Последовательность анализа

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant F as Frontend
    participant A as FastAPI /analyze
    participant D as PhishingDetector
    participant DB as SQLite

    U->>F: вставляет текст, «Проверить сообщение»
    F->>A: POST /api/v1/analyze {text, save_to_history, store_text}
    A->>A: валидация (не пусто, ≤ 10 000 символов)
    A->>D: analyze(text)
    D->>D: truncate(5000) → normalize → TF-IDF
    D->>D: P(фишинг) = sigmoid-калибровка(decision_function)
    D->>D: уровень риска по порогам low / high
    D->>D: вклад признаков x_i·w_i, поиск их позиций в тексте
    D->>D: эвристические индикаторы (отдельно от модели)
    D-->>A: AnalysisResult
    A->>A: текст объяснения и рекомендации
    opt история включена
        A->>DB: INSERT (без текста, если store_text = false)
    end
    A-->>F: JSON AnalysisResponse
    F-->>U: вердикт, шкала, пометки в тексте, рекомендации
```

## 4. Алгоритм классификации

```mermaid
flowchart TD
    s([Текст сообщения]) --> v{Пустой или длиннее 10 000?}
    v -- да --> e[[Ошибка 422 / 413]]
    v -- нет --> t[Первые 5 000 символов]
    t --> n[Нормализация: HTML, Unicode, регистр,<br/>urltoken / emailtoken / numtoken]
    n --> f[TF-IDF: слова 1–2 + символы 3–5]
    f --> m[Линейная модель: score = b + Σ xᵢ·wᵢ]
    m --> c[Калибровка Платта: p = σ(a·score + c)]
    c --> d{p ≥ порог решения?}
    d -- да --> ph[Класс «фишинг»]
    d -- нет --> lg[Класс «легитимное»]
    c --> a{Английский текст и есть слова<br/>из словаря модели?}
    a -- нет --> rM
    a -- да --> r{p < low?}
    r -- да --> rl[Риск низкий]
    r -- нет --> rh{p ≥ high?}
    rh -- да --> rH[Риск высокий]
    rh -- нет --> rM[Риск средний]
    s --> i[Эвристические индикаторы по всему тексту]
    ph & lg & rl & rM & rH & i --> out([Ответ с объяснением])
```

## 5. Варианты использования

```mermaid
flowchart LR
    user([Пользователь])
    user --- uc1((Проверить сообщение))
    user --- uc2((Проверить CSV-файл<br/>и скачать результаты))
    user --- uc3((Просмотреть, найти,<br/>удалить запись истории))
    user --- uc4((Очистить историю))
    user --- uc5((Посмотреть статистику))
    user --- uc6((Изучить метрики модели))
    user --- uc7((Настроить хранение данных))
    uc1 -.include.-> uc8((Получить объяснение<br/>и рекомендации))
```

## 6. Развёртывание

```mermaid
flowchart LR
    browser([Браузер]) -- "127.0.0.1:8080" --> nginx
    subgraph compose["docker compose"]
        nginx["frontend: nginx<br/>статические файлы + прокси /api"] -- "http://backend:8000" --> backend["backend: uvicorn + FastAPI<br/>непривилегированный пользователь"]
        backend --- vol[("том phishguard-data<br/>SQLite")]
    end
```

Подробно — `docs/DEPLOYMENT.md`.

## 7. Архитектурные ограничения

- Нет внешних AI API и GPU; модель — несколько десятков МБ, анализ одного сообщения занимает
  миллисекунды на CPU (измерения — `docs/ML_EXPERIMENTS.md`).
- SQLite достаточно для однопользовательской локальной системы; переход на PostgreSQL
  потребовал бы только смены `PHISHGUARD_DATABASE_URL` (SQLAlchemy).
- Миграции схемы (Alembic) не используются: схема создаётся `create_all`, версия 1 (D-007).
