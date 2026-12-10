# Модели

Бинарный артефакт модели (`phishguard_model.joblib`, ~десятки МБ) не хранится в Git.
В Git хранится только `model_card.json` — паспорт модели с версией, гиперпараметрами,
порогами риска, метриками и **SHA-256 артефакта**.

Получить модель можно двумя способами:

1. Скачать опубликованную модель из GitHub Release (проверяется SHA-256 из `model_card.json`):
   ```bash
   uv run python scripts/download_model.py
   ```
2. Обучить заново (≈30–40 минут на CPU ноутбука):
   ```bash
   uv run python scripts/download_data.py
   uv run python scripts/prepare_data.py
   uv run python scripts/train.py
   ```
   Повторное обучение перезаписывает `model_card.json` (новая дата и хэш артефакта).

Backend загружает артефакт только если его SHA-256 совпадает с `model_card.json`
(защита от подмены pickle-файла, см. `docs/SECURITY.md`).
