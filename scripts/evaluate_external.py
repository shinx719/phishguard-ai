"""Evaluate the current model on an external, locally stored set of real messages.

Usage: uv run python scripts/evaluate_external.py data/external/<file>.csv [more.csv ...]
Format: see data/external/README.md. Only aggregated metrics are written
(experiments/metrics/external_eval.json); message texts are never printed or saved.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from ml.evaluation.metrics import binary_metrics  # noqa: E402
from ml.inference.detector import PhishingDetector  # noqa: E402

OUT = ROOT / "experiments" / "metrics" / "external_eval.json"
REQUIRED = ["text", "label", "channel", "language", "consent"]
EXAMPLE_MARK = "ПРИМЕР (вымышленный)"


def load(paths: list[Path]) -> tuple[pd.DataFrame, dict]:
    frame = pd.concat([pd.read_csv(p, dtype=str) for p in paths], ignore_index=True)
    missing = [c for c in REQUIRED if c not in frame.columns]
    if missing:
        raise SystemExit(f"missing columns: {missing}")
    stats = {"rows_in_files": int(len(frame))}
    frame = frame[frame["consent"].str.strip().str.lower() == "yes"]
    frame = frame[~frame["text"].fillna("").str.contains(EXAMPLE_MARK, regex=False)]
    frame = frame[frame["label"].isin(["0", "1"]) & frame["text"].fillna("").str.strip().ne("")]
    frame = frame.drop_duplicates(subset="text")
    frame["label"] = frame["label"].astype(int)
    stats["rows_used"] = int(len(frame))
    return frame.reset_index(drop=True), stats


def summarize(frame: pd.DataFrame) -> dict:
    out: dict = {"n": int(len(frame)), "labels": frame["label"].value_counts().to_dict()}
    if frame["label"].nunique() == 2:
        out["metrics"] = binary_metrics(
            frame["label"], frame["pred"], frame["prob"], probabilities=frame["prob"]
        )
    else:
        out["flagged_as_phishing"] = float(frame["pred"].mean())
    out["risk_levels"] = {
        str(lab): g["risk"].value_counts().to_dict() for lab, g in frame.groupby("label")
    }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    frame, stats = load(args.files)
    if frame.empty:
        raise SystemExit("no usable rows (consent=yes, label 0/1, non-empty text)")
    detector = PhishingDetector.load(ROOT / "models")
    results = [detector.analyze(t) for t in frame["text"]]
    frame["prob"] = [r.phishing_probability for r in results]
    frame["pred"] = [int(r.is_phishing) for r in results]
    frame["risk"] = [r.risk_level for r in results]
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": detector.version,
        "data": stats,
        "files_sha256_12": [hashlib.sha256(p.read_bytes()).hexdigest()[:12] for p in args.files],
        "overall": summarize(frame),
        "by_language": {k: summarize(g) for k, g in frame.groupby("language")},
        "by_channel": {k: summarize(g) for k, g in frame.groupby("channel")},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(report["by_language"], indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
