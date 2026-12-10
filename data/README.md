# Данные

Исходные и обработанные данные не хранятся в Git (лицензии CC BY 4.0 разрешают
распространение, но объём ~100 МБ избыточен для репозитория). Они воспроизводимо
скачиваются и собираются скриптами:

```bash
uv run python scripts/download_data.py   # data/raw/: 7 файлов, контрольные суммы проверяются
uv run python scripts/prepare_data.py    # data/processed/dataset.csv + отчёт
```

- `raw/` — исходные файлы провайдеров (Zenodo, Mendeley Data), см. `ml/configs/datasets.json`.
- `processed/dataset.csv` — единый формат: `id, text, label, source, channel, language, group, split`.
- `phishguard.db` — SQLite-база истории проверок (создаётся backend автоматически).

Происхождение, лицензии и статистика — `docs/DATASETS.md`; отчёт об очистке и утечках —
`experiments/metrics/dataset_report.json`.
