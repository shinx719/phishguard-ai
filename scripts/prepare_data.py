"""Build data/processed/dataset.csv from raw corpora (unify, clean, deduplicate, split).

Usage: uv run python scripts/prepare_data.py
Outputs:
  data/processed/dataset.csv                  unified dataset with split column
  experiments/metrics/dataset_report.json     cleaning, distribution and leakage report
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ml.training.dataset import clean, describe, leakage_report, load_raw, split  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
OUT_DATA = ROOT / "data" / "processed" / "dataset.csv"
OUT_REPORT = ROOT / "experiments" / "metrics" / "dataset_report.json"


def main() -> int:
    raw, accounting = load_raw(RAW_DIR)
    cleaned, cleaning = clean(raw)
    data = split(cleaned)
    data.insert(0, "id", range(1, len(data) + 1))
    report = {
        "sources": accounting,
        "cleaning": cleaning,
        "statistics": describe(data),
        "leakage": leakage_report(data),
    }
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    columns = ["id", "text", "label", "source", "channel", "language", "group", "split"]
    data[columns].to_csv(OUT_DATA, index=False)
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    stats = report["statistics"]
    print(f"rows: {stats['total']}  labels: {stats['label_counts']}")
    print(f"splits: {stats['by_split_label']}")
    print(f"cleaning: {cleaning}")
    print(f"leakage: {report['leakage']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
