# REST API

Базовый путь: `/api/v1`. Интерактивная документация: Swagger UI — `/docs`,
схема OpenAPI — `/api/v1/openapi.json`. Реализация — `backend/app/routers/`, схемы —
`backend/app/schemas.py`, типы для фронтенда — `frontend/src/api/types.ts`.

## Эндпоинты

| Метод | Путь | Назначение | Успех | Ошибки |
|---|---|---|---|---|
| GET | `/health` | Состояние API, модели и БД | 200 | — |
| POST | `/analyze` | Анализ сообщения | 200 | 413, 422, 503 |
| POST | `/analyze/batch` | Пакетный анализ CSV (multipart, поле `file`) | 200 | 413, 422, 503 |
| GET | `/history` | Список проверок с фильтрами и поиском | 200 | 422 |
| GET | `/history/{id}` | Полный результат проверки | 200 | 404 |
| DELETE | `/history/{id}` | Удалить запись | 204 | 404 |
| DELETE | `/history` | Очистить историю | 200 `{"deleted": n}` | — |
| GET | `/statistics?days=30` | Статистика проверок (1–365 дней динамики) | 200 | 422 |
| GET | `/model/info` | Паспорт модели, датасет, ограничения | 200 | 503 |
| GET | `/model/metrics` | Метрики экспериментов из `experiments/metrics` | 200 | 404 |
| GET | `/settings` | Настройки хранения | 200 | — |
| PUT | `/settings` | Изменить настройки хранения | 200 | 422 |

`/settings` добавлен сверх таблицы ТЗ для сущности `ApplicationSettings` (D-008).

## Единый формат ошибок

```json
{ "error": { "code": "message_too_long", "message": "Сообщение длиннее 10000 символов",
             "details": { "length": 12000, "limit": 10000 } } }
```

| Код | HTTP | Когда |
|---|---|---|
| `validation_error` | 422 | Неверная схема, пустой текст, некорректный JSON. В `details` — путь и тип ошибки; **введённые значения не возвращаются** |
| `message_too_long` | 413 | Текст длиннее `PHISHGUARD_MAX_MESSAGE_CHARS` (10 000) |
| `payload_too_large` | 413 | Тело запроса больше 2 МБ |
| `file_too_large` / `too_many_rows` | 413 | CSV больше 1 МБ / больше 500 строк |
| `invalid_encoding` / `invalid_csv` / `empty_csv` | 422 | CSV не в UTF-8 / не разбирается / пуст |
| `not_found` | 404 | Нет записи или маршрута |
| `model_unavailable` | 503 | Файлы модели отсутствуют или не прошли проверку SHA-256 |
| `metrics_not_found` | 404 | Нет файлов метрик (обучение не выполнялось) |
| `internal_error` | 500 | Непредвиденная ошибка (в лог пишется только тип исключения) |

## POST /analyze

Запрос:

```json
{ "text": "Dear customer, verify your password at http://bit.ly/x",
  "save_to_history": true,
  "store_text": false }
```

- `text` — 1…10 000 символов, не только пробелы.
- `save_to_history` (по умолчанию `true`) — сохранить результат; игнорируется, если история
  выключена в `/settings`.
- `store_text` (по умолчанию `false`) — сохранить и сам текст. Без этого в базе хранятся
  только вердикт, вероятность, идентификаторы индикаторов и объяснение без фрагментов текста.

Ответ (сокращён):

```json
{
  "id": 17,
  "created_at": "2026-12-10T19:20:11Z",
  "verdict": "phishing",
  "is_phishing": true,
  "phishing_probability": 0.9731,
  "risk_level": "high",
  "thresholds": { "low": 0.08, "decision": 0.42, "high": 0.83 },
  "explanation": {
    "summary": "Модель классифицирует сообщение как фишинговым: …",
    "model_factors_phishing": [
      { "feature": "word:verify your", "label": "verify your", "block": "word",
        "contribution": 0.91, "spans": [{ "start": 15, "end": 26 }] }
    ],
    "model_factors_legitimate": [],
    "contribution_totals": { "intercept": -2.1, "word": 4.0, "char": 1.9 }
  },
  "indicators": [
    { "id": "url_shortener", "category": "url", "severity": "high",
      "title": "Сокращённая ссылка", "description": "…",
      "matches": [{ "start": 40, "end": 55, "text": "http://bit.ly/x" }] }
  ],
  "recommendations": ["Не отвечайте на сообщение …"],
  "analyzed_text": "Dear customer, verify your password at http://bit.ly/x",
  "language": "en",
  "model_applicable": true,
  "warnings": [],
  "truncated": false,
  "model_version": "1.0.0",
  "processing_time_ms": 6.4,
  "text_stored": false
}
```

Значения в примере иллюстративные; реальные пороги — в `models/model_card.json`.

Пояснения к полям:

- `phishing_probability` — **калиброванная** вероятность (сигмоидная калибровка Платта на
  валидационной выборке), а не сырой выход классификатора.
- `risk_level`: `low` при p < `thresholds.low`, `high` при p ≥ `thresholds.high`, иначе
  `medium` (зона неопределённости). `verdict` определяется порогом `thresholds.decision`.
- `model_factors_*` — точный вклад признаков линейной модели:
  `score = intercept + Σ contribution`. `block`: `word` — слово/биграмма, `char` — символьная
  n-грамма.
- Все `start`/`end` — индексы символов в `analyzed_text` (очищенный от HTML текст).
- `indicators` — результат эвристического анализа, **не влияет** на `verdict`.
- `model_applicable = false`, если текст не на английском или в нём нет ни одного слова из словаря
  модели: добавляются предупреждения, `risk_level` принудительно `medium` (D-019); класс и
  вероятность остаются выходом модели.

## POST /analyze/batch

`multipart/form-data`, поле `file` — CSV в UTF-8 (BOM допускается). Если в первой строке есть
колонка `text`, берётся она, иначе первая колонка всех строк. Ограничения: ≤ 1 МБ, ≤ 500
строк. Результаты не сохраняются в историю.

```json
{ "total": 3, "analyzed": 2, "failed": 1, "phishing": 1,
  "items": [ { "row": 1, "text_preview": "Your account…", "verdict": "phishing",
               "phishing_probability": 0.97, "risk_level": "high",
               "indicator_ids": ["url_present"], "error": null } ],
  "model_version": "1.0.0", "processing_time_ms": 21.3 }
```

Экспорт результатов в CSV выполняет фронтенд; ячейки, начинающиеся с `= + - @`,
экранируются (защита от CSV-инъекций).

## GET /history

Параметры: `page` (≥1), `page_size` (1–100, по умолчанию 20), `verdict`
(`phishing|legitimate`), `risk_level` (`low|medium|high`), `search` (≤100 символов; ищет по
сохранённому тексту и идентификаторам индикаторов), `date_from`, `date_to` (ISO 8601).
Сортировка — от новых к старым. Ответ: `{items, total, page, page_size}`; элемент содержит
`preview` (первые 120 символов) только если текст сохранялся.

## GET /statistics

Статистика **пользовательских проверок** — не путать с качеством модели:
`total`, `phishing`, `legitimate`, `by_risk_level`, `daily` (по дням за `days`),
`indicator_frequency`, `average_processing_time_ms`.

## GET /model/info, GET /model/metrics

`/model/info` — содержимое `model_card.json` (алгоритм, версия, гиперпараметры, пороги,
размеры выборок, метрики на тесте, SHA-256 артефакта), статистика датасета и список
ограничений. `/model/metrics` — сравнение моделей, итоговые метрики, абляция, качество по
источникам; все значения читаются из `experiments/metrics/*.json`, сформированных
`scripts/train.py`. Поле `bilingual` — сводка `scripts/experiments_ru.py`
(`ru_experiments.json`): эксперименты EXP-01…05 и итоговая модель по наборам `en_test`,
`ru_test`, `ru_live`, `ru_unk`, `ru_spam`; `null`, если эксперименты не запускались. Первый
элемент `limitations` зависит от языков модели (`dataset.languages` в карточке).

## Ограничения размера

- Тело запроса — 2 МБ (middleware, ответ 413 до чтения тела).
- Текст — 10 000 символов; модель анализирует первые 5 000, индикаторы — весь текст
  (в ответе `truncated: true` и предупреждение).
