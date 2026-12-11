# Модели

Бинарный артефакт модели (`phishguard_model.joblib`, ~десятки МБ) не хранится в Git.
В Git хранится только `model_card.json` — паспорт модели с версией, гиперпараметрами,
порогами риска, метриками и **SHA-256 артефакта**.

Получить модель можно двумя способами:

1. Скачать опубликованную модель из GitHub Release (проверяется SHA-256 из `model_card.json`):
   ```bash
   uv run python scripts/download_model.py
   ```
2. Обучить заново. Текущая модель v1.1.0 (английский и русский):
   ```bash
   uv sync --group nlp                     # torch + transformers для перевода
   uv run python scripts/download_data.py
   uv run python scripts/prepare_data.py
   uv run --group nlp python scripts/translate_corpus.py
   uv run --group nlp python scripts/experiments_ru.py --embeddings --save
   ```
   Англоязычная модель v1.0.0 (базовая линия) обучается `uv run python scripts/train.py`
   (≈30–40 минут на CPU). Оба скрипта перезаписывают `model_card.json` (новая дата и хэш
   артефакта). Перевод на CPU и GPU побитово не совпадает, поэтому повторно обученная модель
   может немного отличаться от опубликованной (см. `docs/ML_EXPERIMENTS.md`, раздел 11.8).

Backend загружает артефакт только если его SHA-256 совпадает с `model_card.json`
(защита от подмены pickle-файла, см. `docs/SECURITY.md`).
