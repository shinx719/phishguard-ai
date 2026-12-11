"""Bilingual (RU/EN) experiments EXP-01..EXP-05; optionally saves the joint model artifact.

Usage:
  uv run python scripts/experiments_ru.py                  # EXP-01..04 (TF-IDF)
  uv run --group nlp python scripts/experiments_ru.py --embeddings   # + EXP-05 (multilingual-e5)
  add --save to store the selected joint model in models/ (version MODEL_VERSION)

Data (see docs/DATA_SOURCES.md):
  en       data/processed/dataset.csv          real English corpus, provenance real_native
  ru_tr    data/interim/translated_ru.csv      machine translation of an EN sample, provenance
                                               translated; inherits split and group of the original
  ru_live  alt-gnome/telegram-spam, label 0    real Russian chat messages (real_native), all
                                               legitimate: used ONLY for evaluation (FPR)
  ru_unk   zhiznmart, label 0                  Russian shop-chat messages, provenance unknown
                                               (templated texts): evaluation only, reported apart
  ru_spam  spam parts of both sets             spam/scam ads, not phishing: diagnostic only

Protocol: every choice (n-gram set, hyper-parameters, final model, calibration, thresholds) uses
the validation split; the test split and the real Russian sets are evaluated once, at the end.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.calibration import CalibratedClassifierCV  # noqa: E402
from sklearn.frozen import FrozenEstimator  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402
from train import environment  # noqa: E402  (scripts/train.py, same directory)

from ml.evaluation.metrics import (  # noqa: E402
    binary_metrics,
    raw_scores,
    risk_level,
    select_risk_thresholds,
)
from ml.features.pipeline import FeatureConfig, build_feature_pipeline, feature_names  # noqa: E402
from ml.inference.detector import PhishingDetector, save_artifacts  # noqa: E402
from ml.preprocessing.text import detect_script_language  # noqa: E402
from ml.training.dataset import clean  # noqa: E402
from ml.training.models import SPECS_BY_KEY  # noqa: E402

MODEL_VERSION = "1.1.0"
METRIC_KEYS = ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "brier_score")
RAW = ROOT / "data" / "raw"
TRANSLATED = ROOT / "data" / "interim" / "translated_ru.csv"
METRICS = ROOT / "experiments" / "metrics" / "ru_experiments.json"
REPORT_LOG = ROOT / "experiments" / "reports" / "ru_experiments_log.txt"
MODELS_DIR = ROOT / "models"
E5_MODEL = "intfloat/multilingual-e5-small"
E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
E5_MAX_TOKENS = 256
# Feature set E selected for the English model (word 1-2 + char_wb 3-5, no text statistics).
BASE = FeatureConfig(use_stats=False)
N_GRAM_SETS = {
    "word+char": BASE,
    "word": FeatureConfig(use_char=False, use_stats=False),
    "char": FeatureConfig(use_word=False, use_stats=False),
}
GRIDS = {
    "linear_svm": SPECS_BY_KEY["linear_svm"],
    "logistic_regression": SPECS_BY_KEY["logistic_regression"],
}

_lines: list[str] = []


def log(message: str) -> None:
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
    print(line, flush=True)
    _lines.append(line)


# ---------------------------------------------------------------- data


def load_data() -> dict[str, pd.DataFrame]:
    en = pd.read_csv(ROOT / "data" / "processed" / "dataset.csv")
    en["provenance"] = "real_native"
    en["corpus"] = "en"

    tr = pd.read_csv(TRANSLATED)
    tr["language"] = tr["text"].map(detect_script_language)
    # "mixed" is kept: real Russian messages also contain Latin names, brands and headers,
    # and dropping it would remove 8 % of legitimate vs 5 % of phishing translations.
    bad = ~tr["language"].isin(["ru", "mixed"])
    log(f"ru_tr: {len(tr)} translated, {int(bad.sum())} dropped (left untranslated: Latin script)")
    tr = tr[~bad]
    groups = tr.set_index("en_id")[["group", "split"]]
    tr_clean, rep = clean(tr.drop(columns=["group"]))
    tr_clean = tr_clean.drop(columns=["group", "split"]).join(groups, on="en_id")
    log(f"ru_tr cleaning: {rep}")
    tr_clean["provenance"] = "translated"
    tr_clean["corpus"] = "ru"

    alt = pd.read_parquet(RAW / "alt_gnome_telegram_spam.parquet")
    zh = pd.read_csv(RAW / "zhiznmart_messages.csv")
    native = pd.concat(
        [
            pd.DataFrame({"text": alt["text"], "label": alt["label"], "source": "alt_gnome"}),
            pd.DataFrame({"text": zh["message"], "label": zh["label"], "source": "zhiznmart"}),
        ],
        ignore_index=True,
    )
    native, rep = clean(native)
    log(f"native ru cleaning: {rep}")
    native = native[native["language"] == "ru"]
    return {
        "en": en,
        "ru_tr": tr_clean.reset_index(drop=True),
        "ru_live": native[(native["source"] == "alt_gnome") & (native["label"] == 0)],
        "ru_unk": native[(native["source"] == "zhiznmart") & (native["label"] == 0)],
        "ru_spam": native[native["label"] == 1],
    }


def part(data: pd.DataFrame, split: str) -> pd.DataFrame:
    return data[data["split"] == split]


# ---------------------------------------------------------------- models


class TfidfModel:
    def __init__(self, config: FeatureConfig, key: str, params: dict):
        self.config, self.key, self.params = config, key, params
        self.features = build_feature_pipeline(config)
        self.clf = GRIDS[key].factory(**params)

    def fit(self, texts, y):
        self.clf.fit(self.features.fit_transform(texts), y)
        return self

    def transform(self, texts):
        return self.features.transform(texts)

    def scores(self, texts) -> np.ndarray:
        return raw_scores(self.clf, self.transform(texts))

    def predict(self, texts) -> np.ndarray:
        return self.clf.predict(self.transform(texts))


def prior_weights(frame: pd.DataFrame, phishing_share: float) -> np.ndarray:
    """Sample weights giving every corpus ('en', 'ru') the same phishing share.

    The translated sample has 41 % phishing against 17 % in the English corpus. Unweighted,
    a joint model learns "Cyrillic text -> phishing" from the class prior alone (D-023).
    """
    weights = np.ones(len(frame))
    for _, rows in frame.groupby("corpus"):
        share = rows["label"].mean()
        for label, target in ((1, phishing_share), (0, 1 - phishing_share)):
            idx = rows.index[rows["label"] == label]
            current = share if label == 1 else 1 - share
            weights[frame.index.get_indexer(idx)] = target / current
    return weights


def tune(
    train: pd.DataFrame,
    val_sets: dict[str, pd.DataFrame],
    config: FeatureConfig,
    key: str,
    sample_weight: np.ndarray | None = None,
):
    """Grid search on validation; score = mean F1 over the given validation sets."""
    best, rows = None, []
    features = build_feature_pipeline(config)
    X_train = features.fit_transform(train["text"])  # noqa: N806
    X_vals = {name: features.transform(v["text"]) for name, v in val_sets.items()}  # noqa: N806
    for params in GRIDS[key].grid:
        clf = GRIDS[key].factory(**params).fit(X_train, train["label"], sample_weight=sample_weight)
        f1s = {n: float(f1_score(val_sets[n]["label"], clf.predict(X))) for n, X in X_vals.items()}
        score = float(np.mean(list(f1s.values())))
        rows.append({"params": params, "val_f1": f1s, "score": score})
        if best is None or score > best[0]:
            best = (score, params, clf)
    model = TfidfModel(config, key, best[1])
    model.features, model.clf = features, best[2]
    return model, rows


def evaluate(model, sets: dict[str, pd.DataFrame]) -> dict:
    out = {}
    for name, frame in sets.items():
        pred = model.predict(frame["text"])
        if frame["label"].nunique() == 2:
            out[name] = binary_metrics(frame["label"], pred, model.scores(frame["text"]))
        else:
            out[name] = {"n": int(len(frame)), "flagged_as_phishing": float(np.mean(pred == 1))}
    return out


# ---------------------------------------------------------------- embeddings (EXP-05)


def embed(texts: list[str], cache: Path) -> np.ndarray:
    if cache.exists():
        return np.load(cache)
    import torch
    from transformers import AutoModel, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(E5_MODEL, revision=E5_REVISION)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    enc_model = AutoModel.from_pretrained(E5_MODEL, revision=E5_REVISION).eval().to(device)
    order = np.argsort([len(t) for t in texts])
    out = np.zeros((len(texts), enc_model.config.hidden_size), dtype=np.float32)
    start = time.time()
    with torch.inference_mode():
        for b in range(0, len(texts), 64):
            idx = order[b : b + 64]
            batch = ["query: " + str(texts[i])[:3000] for i in idx]
            enc = tok(
                batch, padding=True, truncation=True, max_length=E5_MAX_TOKENS, return_tensors="pt"
            ).to(device)
            hidden = enc_model(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            pooled = (hidden * mask).sum(1) / mask.sum(1)
            out[idx] = torch.nn.functional.normalize(pooled, dim=-1).cpu().numpy()
            if (b // 64) % 100 == 0:
                log(
                    f"  e5: {b + len(idx)}/{len(texts)} "
                    f"({(b + len(idx)) / (time.time() - start):.0f}/s)"
                )
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, out)
    return out


def exp05(data: dict[str, pd.DataFrame], cache_dir: Path) -> dict:
    sets = {
        "en_train": part(data["en"], "train"),
        "ru_train": part(data["ru_tr"], "train"),
        "en_val": part(data["en"], "val"),
        "ru_val": part(data["ru_tr"], "val"),
        "en_test": part(data["en"], "test"),
        "ru_test": part(data["ru_tr"], "test"),
        "ru_live": data["ru_live"],
        "ru_unk": data["ru_unk"],
        "ru_spam": data["ru_spam"],
    }
    vec = {n: embed(list(f["text"]), cache_dir / f"e5_{n}.npy") for n, f in sets.items()}
    results = {}
    for train_name, train_keys in (("en_only", ["en_train"]), ("joint", ["en_train", "ru_train"])):
        X = np.vstack([vec[k] for k in train_keys])  # noqa: N806
        y = np.concatenate([sets[k]["label"].to_numpy() for k in train_keys])
        frame = pd.concat([sets[k] for k in train_keys], ignore_index=True)
        share = float(sets["en_train"]["label"].mean())
        w = prior_weights(frame, share) if len(train_keys) > 1 else None
        grid = []
        for c in (0.3, 1.0, 3.0, 10.0):
            clf = LogisticRegression(C=c, class_weight="balanced", max_iter=5000).fit(
                X, y, sample_weight=w
            )
            f1s = {
                k: float(f1_score(sets[k]["label"], clf.predict(vec[k])))
                for k in ("en_val", "ru_val")
            }
            grid.append((float(np.mean(list(f1s.values()))), c, clf, f1s))
        score, c, clf, f1s = max(grid, key=lambda g: g[0])
        res = {"C": c, "val_f1": f1s, "grid": [{"C": g[1], "val_f1": g[3]} for g in grid]}
        for k in ("en_test", "ru_test", "ru_live", "ru_unk", "ru_spam"):
            pred = clf.predict(vec[k])
            if sets[k]["label"].nunique() == 2:
                res[k] = binary_metrics(sets[k]["label"], pred, clf.decision_function(vec[k]))
            else:
                res[k] = {"n": int(len(pred)), "flagged_as_phishing": float(np.mean(pred == 1))}
        results[train_name] = res
        log(
            f"EXP-05 e5 {train_name}: C={c} val {f1s} | en_test F1 {res['en_test']['f1']:.4f} "
            f"ru_test F1 {res['ru_test']['f1']:.4f} "
            f"ru_live flagged {res['ru_live']['flagged_as_phishing']:.4f}"
        )
    return results


# ---------------------------------------------------------------- main


def summary(name: str, res: dict) -> str:
    parts = []
    for k, v in res.items():
        parts.append(
            f"{k} F1 {v['f1']:.4f}" if "f1" in v else f"{k} flagged {v['flagged_as_phishing']:.4f}"
        )
    return f"{name}: " + " | ".join(parts)


def main() -> int:  # noqa: PLR0915
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embeddings", action="store_true", help="run EXP-05 (needs --group nlp)")
    parser.add_argument("--save", action="store_true", help="save the selected joint model")
    args = parser.parse_args()
    started = time.time()
    data = load_data()
    en, ru = data["en"], data["ru_tr"]
    report: dict = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "data": {
            "en": {
                s: {
                    str(k): int(v)
                    for k, v in part(en, s)["label"].value_counts().sort_index().items()
                }
                for s in ("train", "val", "test")
            },
            "ru_tr": {
                s: {
                    str(k): int(v)
                    for k, v in part(ru, s)["label"].value_counts().sort_index().items()
                }
                for s in ("train", "val", "test")
            },
            "ru_live": int(len(data["ru_live"])),
            "ru_unk": int(len(data["ru_unk"])),
            "ru_spam": int(len(data["ru_spam"])),
        },
    }
    log(f"data: {report['data']}")
    eval_sets = {
        "en_test": part(en, "test"),
        "ru_test": part(ru, "test"),
        "ru_live": data["ru_live"],
        "ru_unk": data["ru_unk"],
        "ru_spam": data["ru_spam"],
    }

    # EXP-01: the released English model, unchanged
    detector = PhishingDetector.load(MODELS_DIR)
    exp01 = {}
    for name, frame in eval_sets.items():
        proba = detector.predict_proba(list(frame["text"]))
        pred = (proba >= detector.thresholds["decision"]).astype(int)
        exp01[name] = (
            binary_metrics(frame["label"], pred, proba, probabilities=proba)
            if frame["label"].nunique() == 2
            else {"n": int(len(frame)), "flagged_as_phishing": float(np.mean(pred == 1))}
        )
    report["EXP-01_en_model"] = {"model_version": detector.version, "results": exp01}
    log(summary("EXP-01 EN model v" + detector.version, exp01))

    # n-gram study on the Russian (translated) corpus, Logistic Regression, validation only
    ru_train, ru_val = part(ru, "train"), part(ru, "val")
    ngram = {}
    for name, config in N_GRAM_SETS.items():
        _, rows = tune(ru_train, {"ru_val": ru_val}, config, "logistic_regression")
        ngram[name] = max(rows, key=lambda r: r["score"])
        log(f"n-grams {name}: best {ngram[name]['params']} RU val F1 {ngram[name]['score']:.4f}")
    report["ngram_study_ru_val"] = ngram

    # EXP-02/03: Russian-only models
    for exp, key in (("EXP-02_ru_svm", "linear_svm"), ("EXP-03_ru_logreg", "logistic_regression")):
        model, rows = tune(ru_train, {"ru_val": ru_val}, BASE, key)
        res = evaluate(model, eval_sets)
        report[exp] = {"params": model.params, "grid": rows, "results": res}
        log(summary(f"{exp} {model.params}", res))

    # EXP-04: joint EN+RU models, selection by mean(EN val F1, RU val F1).
    # Variant "prior_balanced" (default, D-023) reweights the RU rows to the EN phishing share;
    # the unweighted variant is kept for comparison.
    joint_train = pd.concat([part(en, "train"), ru_train], ignore_index=True)
    val_sets = {"en_val": part(en, "val"), "ru_val": ru_val}
    en_share = float(part(en, "train")["label"].mean())
    weights = prior_weights(joint_train, en_share)
    joint = {}
    for variant, w in (("unweighted", None), ("prior_balanced", weights)):
        for key in ("linear_svm", "logistic_regression"):
            model, rows = tune(joint_train, val_sets, BASE, key, w)
            res = evaluate(model, eval_sets)
            name = f"EXP-04_joint_{key}" + ("" if variant == "unweighted" else "_balanced")
            report[name] = {
                "params": model.params,
                "weights": variant,
                "grid": rows,
                "results": res,
            }
            log(summary(f"{name} {model.params}", res))
            if variant == "prior_balanced":
                joint[key] = (model, rows, res)
    best_key = max(joint, key=lambda k: max(r["score"] for r in joint[k][1]))
    model = joint[best_key][0]
    log(f"selected joint model by validation (prior-balanced): {best_key} {model.params}")

    # Calibration and thresholds on the joint validation split
    # Calibration and thresholds need the same class prior as training (EN phishing share in
    # both languages): RU validation phishing is subsampled to that share, deterministically.
    # With the raw RU share (40 %) the F1-optimal threshold drops and real Russian messages get
    # more false alarms; with weights in calibration only, scale and thresholds disagree.
    ru_phish = ru_val[ru_val["label"] == 1]
    ru_legit = ru_val[ru_val["label"] == 0]
    keep = round(len(ru_legit) * en_share / (1 - en_share))
    ru_val_matched = pd.concat([ru_legit, ru_phish.sample(n=keep, random_state=42)])
    val = pd.concat([part(en, "val"), ru_val_matched], ignore_index=True)
    log(
        f"calibration set: EN val {len(part(en, 'val'))} + RU val {len(ru_val_matched)} "
        f"(phishing subsampled {len(ru_phish)} -> {keep})"
    )
    calibrator = CalibratedClassifierCV(FrozenEstimator(model.clf), method="sigmoid")
    calibrator.fit(model.transform(val["text"]), val["label"])
    val_p = calibrator.predict_proba(model.transform(val["text"]))[:, 1]
    thresholds = select_risk_thresholds(val["label"], val_p)
    final = {"model_key": best_key, "params": model.params, "thresholds": thresholds}
    for name, frame in {**val_sets, **eval_sets}.items():
        p = calibrator.predict_proba(model.transform(frame["text"]))[:, 1]
        pred = (p >= thresholds["decision"]).astype(int)
        levels = pd.Series([risk_level(x, thresholds) for x in p])
        if frame["label"].nunique() == 2:
            m = binary_metrics(frame["label"], pred, p, probabilities=p)
            m["risk_levels"] = {
                str(lab): levels[frame["label"].to_numpy() == lab].value_counts().to_dict()
                for lab in (0, 1)
            }
        else:
            m = {
                "n": int(len(frame)),
                "flagged_as_phishing": float(pred.mean()),
                "risk_levels": levels.value_counts().to_dict(),
            }
        final[name] = m
    log(f"calibrated joint {best_key}: thresholds {thresholds}")
    log(
        summary(
            "final (calibrated)",
            {
                k: v
                for k, v in final.items()
                if isinstance(v, dict) and ("f1" in v or "flagged_as_phishing" in v)
            },
        )
    )

    # Paired consistency: same message in EN and in RU translation (test split)
    ru_test = part(ru, "test")
    originals = en.set_index("id").loc[ru_test["en_id"], "text"]
    p_ru = calibrator.predict_proba(model.transform(ru_test["text"]))[:, 1]
    p_en = calibrator.predict_proba(model.transform(list(originals)))[:, 1]
    agree = float(np.mean((p_ru >= thresholds["decision"]) == (p_en >= thresholds["decision"])))
    final["paired_test_agreement"] = {
        "n": int(len(ru_test)),
        "same_class": agree,
        "mean_abs_prob_diff": float(np.mean(np.abs(p_ru - p_en))),
    }
    log(f"paired EN/RU agreement on test: {agree:.4f}")

    # Error analysis on translated test (texts are translations of public corpora)
    fn = ru_test[(ru_test["label"] == 1) & (p_ru < thresholds["decision"])]
    fp = ru_test[(ru_test["label"] == 0) & (p_ru >= thresholds["decision"])]
    final["ru_test_errors"] = {
        "false_negatives_by_source": fn["source"].value_counts().to_dict(),
        "false_positives_by_source": fp["source"].value_counts().to_dict(),
    }
    names = feature_names(model.features)
    coef = model.clf.coef_.ravel()
    live_X = model.transform(data["ru_live"]["text"])  # noqa: N806
    live_p = calibrator.predict_proba(live_X)[:, 1]
    flagged = live_X[live_p >= thresholds["decision"]]
    contrib = np.asarray(flagged.multiply(coef).sum(axis=0)).ravel()
    top = np.argsort(contrib)[::-1][:25]
    final["ru_live_false_positive_top_features"] = [[str(names[i]), float(contrib[i])] for i in top]
    report["final_joint_model"] = final

    if args.embeddings:
        report["EXP-05_multilingual_e5"] = {
            "model": E5_MODEL,
            "revision": E5_REVISION,
            "max_tokens": E5_MAX_TOKENS,
            "results": exp05(data, ROOT / "data" / "interim" / "embeddings"),
        }

    sample = list(ru_test["text"].head(200))
    t0 = time.perf_counter()
    for text in sample:
        calibrator.predict_proba(model.transform([text]))
    final["latency_ms_per_message"] = (time.perf_counter() - t0) * 1000 / len(sample)

    if args.save:
        digest = hashlib.sha256()
        for path in (ROOT / "data" / "processed" / "dataset.csv", TRANSLATED):
            digest.update(path.read_bytes())
        data_hash = digest.hexdigest()[:12]
        card = save_artifacts(
            MODELS_DIR,
            model.features,
            model.clf,
            calibrator,
            {
                "name": "PhishGuard AI phishing classifier (RU/EN)",
                "model_version": MODEL_VERSION,
                "model_key": best_key,
                "algorithm": GRIDS[best_key].title,
                "params": model.params,
                "feature_config": BASE.to_dict(),
                "n_features": int(len(names)),
                "thresholds": thresholds,
                "trained_at": report["generated_at"],
                "calibration": "sigmoid (Platt) on joint EN+RU validation split, FrozenEstimator",
                "dataset": {
                    "sha256_12": data_hash,
                    "train": len(joint_train),
                    "val": len(val),
                    "test": len(eval_sets["en_test"]) + len(eval_sets["ru_test"]),
                    "languages": ["en", "ru"],
                    "by_language": {
                        "en": {s: len(part(en, s)) for s in ("train", "val", "test")},
                        "ru": {s: len(part(ru, s)) for s in ("train", "val", "test")},
                    },
                    "ru_provenance": "translated (machine translation of the EN corpus)",
                    "translation_model": "Helsinki-NLP/opus-mt-en-ru@bb09c99",
                },
                # English test metrics keep the v1.0 card layout; per-language metrics below.
                "metrics_test": {k: final["en_test"][k] for k in METRIC_KEYS},
                "metrics_test_by_language": {
                    lang: {k: final[f"{lang}_test"][k] for k in METRIC_KEYS}
                    for lang in ("en", "ru")
                },
                "independently_tested_languages": [],
                "environment": environment(),
                "metrics_ru_live_fpr": final["ru_live"]["flagged_as_phishing"],
            },
        )
        log(f"saved joint model {MODEL_VERSION}, sha256 {card['artifact_sha256']}")

    report["runtime_minutes"] = round((time.time() - started) / 60, 1)
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    METRICS.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    REPORT_LOG.parent.mkdir(parents=True, exist_ok=True)
    REPORT_LOG.write_text("\n".join(_lines) + "\n", encoding="utf-8")
    log(f"done in {report['runtime_minutes']} min -> {METRICS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
