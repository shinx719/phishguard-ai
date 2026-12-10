"""Load raw corpora into a unified format, clean, deduplicate and split.

Unified columns: id, text, label (0 legitimate / 1 phishing), source, channel, language,
group (near-duplicate group for leakage-safe splitting), split (train/val/test).
"""

from __future__ import annotations

import hashlib
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.preprocessing.text import detect_script_language, normalize_text

RANDOM_STATE = 42
# 20 stratified group folds: 3 -> test (15 %), 3 -> validation (15 %), 14 -> train (70 %).
N_FOLDS = 20
TEST_FOLDS = (0, 1, 2)
VAL_FOLDS = (3, 4, 5)
GROUP_PREFIX_TOKENS = 40
MIN_NORMALIZED_CHARS = 3


@dataclass(frozen=True)
class SourceSpec:
    name: str
    file: str
    channel: str  # "email" or "sms"
    # maps original label value -> unified label; values not listed are excluded
    label_map: dict
    description: str


SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        "nazario", "Nazario.csv", "email", {1: 1}, "Nazario phishing corpus: real phishing e-mails"
    ),
    SourceSpec(
        "nigerian_fraud",
        "Nigerian_Fraud.csv",
        "email",
        {1: 1},
        "Advance-fee (419) fraud e-mails soliciting money / bank details",
    ),
    SourceSpec(
        "nazario_5_legit",
        "Nazario_5.csv",
        "email",
        {0: 0},
        "Legitimate e-mails bundled with Nazario_5 (phishing part duplicates Nazario)",
    ),
    SourceSpec(
        "nigerian_5_legit",
        "Nigerian_5.csv",
        "email",
        {0: 0},
        "Legitimate e-mails bundled with Nigerian_5",
    ),
    SourceSpec(
        "spamassassin_ham",
        "SpamAssasin.csv",
        "email",
        {0: 0},
        "SpamAssassin public corpus, ham only (spam excluded)",
    ),
    SourceSpec(
        "enron_ham", "Enron.csv", "email", {0: 0}, "Enron-Spam corpus, ham only (spam excluded)"
    ),
    SourceSpec(
        "sms_smishing",
        "Dataset_5971.zip",
        "sms",
        {"ham": 0, "smishing": 1},
        "Mishra & Soni SMS phishing dataset: ham + smishing (spam excluded)",
    ),
)


def _read_source(raw_dir: Path, spec: SourceSpec) -> pd.DataFrame:
    path = raw_dir / spec.file
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run scripts/download_data.py first")
    if spec.channel == "sms":
        with zipfile.ZipFile(path) as archive, archive.open("Dataset_5971.csv") as fh:
            df = pd.read_csv(fh)
        orig = df["LABEL"].astype(str).str.strip().str.lower()
        text = df["TEXT"]
    else:
        df = pd.read_csv(path)
        orig = df["label"]
        subject = df["subject"].fillna("").astype(str).str.strip()
        body = df["body"].fillna("").astype(str)
        text = np.where(subject != "", subject + "\n\n" + body, body)
    out = pd.DataFrame({"text": pd.Series(text, dtype="string"), "orig_label": orig})
    out["label"] = out["orig_label"].map(spec.label_map)
    out["source"] = spec.name
    out["channel"] = spec.channel
    return out


def load_raw(raw_dir: Path) -> tuple[pd.DataFrame, dict]:
    """Return raw rows with original labels plus per-source accounting."""
    frames, accounting = [], {}
    for spec in SOURCES:
        df = _read_source(raw_dir, spec)
        kept = df[df["label"].notna()].copy()
        accounting[spec.name] = {
            "file": spec.file,
            "rows_in_file": int(len(df)),
            "original_label_counts": {
                str(k): int(v) for k, v in df["orig_label"].value_counts().items()
            },
            "rows_selected": int(len(kept)),
            "description": spec.description,
        }
        frames.append(kept)
    data = pd.concat(frames, ignore_index=True)
    data["label"] = data["label"].astype(int)
    return data.drop(columns=["orig_label"]), accounting


def _group_key(normalized: str) -> str:
    prefix = " ".join(normalized.split()[:GROUP_PREFIX_TOKENS])
    return hashlib.sha1(prefix.encode("utf-8")).hexdigest()[:16]


def clean(data: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    report: dict = {"rows_before": int(len(data))}
    data = data.copy()
    data["text"] = data["text"].fillna("").astype(str)
    missing = data["text"].str.strip() == ""
    report["dropped_empty"] = int(missing.sum())
    data = data[~missing]

    data["normalized"] = data["text"].map(normalize_text)
    too_short = data["normalized"].str.len() < MIN_NORMALIZED_CHARS
    report["dropped_too_short"] = int(too_short.sum())
    data = data[~too_short]

    label_count = data.groupby("normalized")["label"].transform("nunique")
    conflicts = label_count > 1
    report["dropped_label_conflicts"] = int(conflicts.sum())
    data = data[~conflicts]

    before = len(data)
    data = data.drop_duplicates(subset="normalized", keep="first")
    report["dropped_duplicates"] = int(before - len(data))

    data["group"] = data["normalized"].map(_group_key)
    data["language"] = data["text"].map(detect_script_language)
    report["rows_after"] = int(len(data))
    return data.reset_index(drop=True), report


def split(data: pd.DataFrame) -> pd.DataFrame:
    """Leakage-safe stratified group split 70/15/15 with a fixed seed."""
    data = data.copy()
    splitter = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    fold = np.full(len(data), -1)
    for i, (_, test_idx) in enumerate(splitter.split(data, data["label"], data["group"])):
        fold[test_idx] = i
    data["split"] = np.where(
        np.isin(fold, TEST_FOLDS), "test", np.where(np.isin(fold, VAL_FOLDS), "val", "train")
    )
    return data


def leakage_report(data: pd.DataFrame) -> dict:
    def shared(column: str, a: str, b: str) -> int:
        left = set(data.loc[data["split"] == a, column])
        right = set(data.loc[data["split"] == b, column])
        return len(left & right)

    pairs = [("train", "val"), ("train", "test"), ("val", "test")]
    prefix = data["normalized"].str[:200]
    with_prefix = data.assign(prefix200=prefix)
    report = {}
    for a, b in pairs:
        report[f"{a}-{b}"] = {
            "shared_exact_texts": shared("normalized", a, b),
            "shared_groups": shared("group", a, b),
            "shared_200char_prefixes": len(
                set(with_prefix.loc[with_prefix["split"] == a, "prefix200"])
                & set(with_prefix.loc[with_prefix["split"] == b, "prefix200"])
            ),
        }
    return report


def describe(data: pd.DataFrame) -> dict:
    def counts(frame: pd.DataFrame) -> dict:
        return {str(k): int(v) for k, v in frame.value_counts().sort_index().items()}

    length = data["text"].str.len()
    return {
        "total": int(len(data)),
        "label_counts": counts(data["label"]),
        "by_split_label": {
            s: counts(data.loc[data["split"] == s, "label"]) for s in ("train", "val", "test")
        },
        "by_source_label": {src: counts(g["label"]) for src, g in data.groupby("source")},
        "by_channel_label": {ch: counts(g["label"]) for ch, g in data.groupby("channel")},
        "language_counts": counts(data["language"]),
        "text_length_chars": {
            "median": float(length.median()),
            "p90": float(length.quantile(0.9)),
            "p99": float(length.quantile(0.99)),
            "max": int(length.max()),
        },
        "largest_group_size": int(data["group"].value_counts().max()),
        "n_groups": int(data["group"].nunique()),
    }
