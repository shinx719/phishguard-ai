# База данных

SQLite (`data/phishguard.db`, в Docker — том `phishguard-data`), доступ через SQLAlchemy 2.0
ORM — все запросы параметризованы. Схема создаётся при старте backend (`Base.metadata.create_all`),
определение — `backend/app/db.py`.

## ER-диаграмма

```mermaid
erDiagram
    ANALYSES {
        int id PK
        text message_text "NULL, если пользователь не разрешил хранить текст"
        int message_length
        string language "en | ru | mixed | unknown"
        string predicted_class "phishing | legitimate (индекс)"
        string risk_level "low | medium | high (индекс)"
        float model_score "калиброванная вероятность фишинга"
        json detected_indicators "список id индикаторов"
        json explanation "полный ответ API; без фрагментов текста, если текст не хранится"
        string model_version
        float processing_time_ms
        datetime created_at "UTC (индекс)"
    }
    MODEL_VERSIONS {
        int id PK
        string name
        string version UK
        string algorithm
        json metrics "метрики на тестовой выборке из model_card.json"
        string dataset_version "SHA-256 датасета (12 символов)"
        datetime created_at
    }
    APPLICATION_SETTINGS {
        int id PK
        string key UK "history_enabled | store_text_by_default"
        string value "true | false"
    }
    MODEL_VERSIONS ||--o{ ANALYSES : "version = model_version"
```

Связь `ANALYSES.model_version → MODEL_VERSIONS.version` логическая (без внешнего ключа):
история остаётся читаемой, даже если записи версий удалены или модель переобучена.

## Решения

- **Текст по умолчанию не хранится** (ТЗ FR-04). При `store_text=false` из сохраняемого
  `explanation` удаляются `analyzed_text`, совпадения индикаторов и позиции слов. Остаются
  вердикт, вероятность, названия индикаторов и признаки модели (слова словаря модели).
- `ModelVersion` заполняется автоматически при старте из `models/model_card.json`.
- `ApplicationSettings` хранит настройки хранения (`GET/PUT /api/v1/settings`).
- Индексы по `created_at`, `predicted_class`, `risk_level` — для фильтров и статистики.
- Поиск: `ILIKE` по `message_text` и JSON-тексту `detected_indicators` с привязанными
  параметрами.
- Удаление: `DELETE /history/{id}` и `DELETE /history` удаляют строки физически.
- Режим журнала SQLite — WAL (параллельное чтение во время записи).
