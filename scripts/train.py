"""Train, compare and select the phishing classifier; save artifacts and reports.

Usage:
  uv run python scripts/train.py            # full experiment (~30 min on a laptop CPU)
  uv run python scripts/train.py --quick    # small subsample smoke run (no artifacts saved
                                            # unless --output is given)

Protocol (see docs/ML_EXPERIMENTS.md):
  1. preprocessing / feature ablation: Logistic Regression, train -> validation;
  2. hyper-parameter search: 5-fold StratifiedGroupKFold CV on the training split only;
  3. final model choice: best validation F1 (test split is not used for any choice);
  4. sigmoid calibration + risk thresholds on the validation split;
  5. single final evaluation on the test split.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.calibration import CalibratedClassifierCV  # noqa: E402
from sklearn.frozen import FrozenEstimator  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, f1_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.utils.class_weight import compute_sample_weight  # noqa: E402

from ml.evaluation import plots  # noqa: E402
from ml.evaluation.metrics import (  # noqa: E402
    binary_metrics,
    raw_scores,
    risk_level,
    select_risk_thresholds,
)
from ml.features.pipeline import FeatureConfig, build_feature_pipeline, feature_names  # noqa: E402
from ml.inference.detector import ARTIFACT_NAME, save_artifacts, sha256_file  # noqa: E402
from ml.inference.explain import humanize, linear_parameters  # noqa: E402
from ml.preprocessing.text import normalize_text  # noqa: E402
from ml.training.models import MODEL_SPECS, RANDOM_STATE, ModelSpec  # noqa: E402

MODEL_VERSION = "1.0.0"
DATASET = ROOT / "data" / "processed" / "dataset.csv"
METRICS_DIR = ROOT / "experiments" / "metrics"
FIGURES_DIR = ROOT / "experiments" / "figures"
MODELS_DIR = ROOT / "models"
CV_FOLDS = 5
ABLATION_ALPHA = 1 / 16  # = C 16
MIN_GAIN = 0.002  # a more complex feature set must beat a simpler one by this F1 margin

ABLATIONS = [
    (
        "A. lowercase, слова 1-2",
        FeatureConfig(preprocessing="lowercase", use_char=False, use_stats=False),
    ),
    ("B. нормализация, слова 1-2", FeatureConfig(use_char=False, use_stats=False)),
    (
        "C. B + удаление стоп-слов",
        FeatureConfig(stop_words="english", use_char=False, use_stats=False),
    ),
    ("D. B + статистики сообщения", FeatureConfig(use_char=False)),
    ("E. B + символьные n-граммы", FeatureConfig(use_stats=False)),
    ("F. B + символьные n-граммы + статистики", FeatureConfig()),
]


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def fit_classifier(spec: ModelSpec, params: dict, X, y):  # noqa: N803
    clf = spec.factory(**params)
    if spec.needs_sample_weight:
        clf.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
    else:
        clf.fit(X, y)
    return clf


def parallel(pipeline, n_jobs):
    pipeline.named_steps["union"].n_jobs = n_jobs
    return pipeline


def run_ablation(train: pd.DataFrame, val: pd.DataFrame) -> tuple[list[dict], FeatureConfig]:
    rows = []
    for name, config in ABLATIONS:
        start = time.perf_counter()
        pipeline = parallel(build_feature_pipeline(config), 3)
        X_train = pipeline.fit_transform(train["text"].tolist())  # noqa: N806
        X_val = pipeline.transform(val["text"].tolist())  # noqa: N806
        clf = LogisticRegression(
            alpha=ABLATION_ALPHA, class_weight="balanced", max_iter=5000, random_state=RANDOM_STATE
        )
        clf.fit(X_train, train["label"])
        scores = raw_scores(clf, X_val)
        metrics = binary_metrics(val["label"], clf.predict(X_val), scores)
        rows.append(
            {
                "name": name,
                "config": config.to_dict(),
                "n_features": X_train.shape[1],
                "seconds": round(time.perf_counter() - start, 1),
                "val": metrics,
            }
        )
        log(f"ablation {name}: F1={metrics['f1']:.4f} PR-AUC={metrics['pr_auc']:.4f}")
    best_index = 0
    for i, row in enumerate(rows):
        if row["val"]["f1"] > rows[best_index]["val"]["f1"] + MIN_GAIN:
            best_index = i
    return rows, ABLATIONS[best_index][1]


def run_cv(train: pd.DataFrame, config: FeatureConfig) -> dict:
    texts, y, groups = train["text"].to_numpy(), train["label"].to_numpy(), train["group"]
    cv = StratifiedGroupKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    scores: dict = {
        spec.key: {i: {"f1": [], "pr_auc": []} for i in range(len(spec.grid))}
        for spec in MODEL_SPECS
    }
    for fold, (tr, va) in enumerate(cv.split(texts, y, groups)):
        pipeline = parallel(build_feature_pipeline(config), 3)
        X_tr = pipeline.fit_transform(texts[tr].tolist())  # noqa: N806
        X_va = pipeline.transform(texts[va].tolist())  # noqa: N806
        for spec in MODEL_SPECS:
            for i, params in enumerate(spec.grid):
                clf = fit_classifier(spec, params, X_tr, y[tr])
                scores[spec.key][i]["f1"].append(f1_score(y[va], clf.predict(X_va)))
                scores[spec.key][i]["pr_auc"].append(
                    average_precision_score(y[va], raw_scores(clf, X_va))
                )
        log(f"CV fold {fold + 1}/{CV_FOLDS} done")
    result = {}
    for spec in MODEL_SPECS:
        candidates = []
        for i, params in enumerate(spec.grid):
            f1s, aps = scores[spec.key][i]["f1"], scores[spec.key][i]["pr_auc"]
            candidates.append(
                {
                    "params": params,
                    "f1_mean": float(np.mean(f1s)),
                    "f1_std": float(np.std(f1s)),
                    "pr_auc_mean": float(np.mean(aps)),
                    "f1_folds": [float(v) for v in f1s],
                }
            )
        best = max(candidates, key=lambda c: c["f1_mean"])
        result[spec.key] = {"candidates": candidates, "best": best}
        log(f"CV {spec.key}: best {best['params']} F1={best['f1_mean']:.4f}±{best['f1_std']:.4f}")
    return result


def per_message_ms(pipeline, model, texts: list[str]) -> float:
    start = time.perf_counter()
    for text in texts:
        X = pipeline.transform([text])  # noqa: N806
        if hasattr(model, "predict_proba"):
            model.predict_proba(X)
        else:
            model.decision_function(X)
    return (time.perf_counter() - start) * 1000 / len(texts)


def snippet(text: str, limit: int = 160) -> str:
    """Anonymised preview for error analysis: URLs, e-mails and numbers are masked."""
    normalized = normalize_text(text)
    return normalized[:limit] + ("…" if len(normalized) > limit else "")


def group_metrics(frame: pd.DataFrame, column: str) -> dict:
    out = {}
    for value, g in frame.groupby(column):
        tp = int(((g.pred == 1) & (g.label == 1)).sum())
        fn = int(((g.pred == 0) & (g.label == 1)).sum())
        fp = int(((g.pred == 1) & (g.label == 0)).sum())
        tn = int(((g.pred == 0) & (g.label == 0)).sum())
        out[str(value)] = {
            "n": int(len(g)),
            "phishing": tp + fn,
            "legitimate": fp + tn,
            "recall": tp / (tp + fn) if tp + fn else None,
            "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        }
    return out


def environment() -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }


def main() -> int:  # noqa: PLR0915
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--quick", action="store_true", help="subsample for a smoke run")
    parser.add_argument(
        "--output", type=Path, default=None, help="root for outputs (default: repository root)"
    )
    args = parser.parse_args()

    out_root = args.output or (None if args.quick else ROOT)
    metrics_dir = (out_root / "experiments" / "metrics") if out_root else None
    figures_dir = (out_root / "experiments" / "figures") if out_root else None
    models_dir = (out_root / "models") if out_root else None

    data = pd.read_csv(DATASET, keep_default_na=False)
    if args.quick:
        data = data.groupby(["split", "label"], group_keys=False).sample(
            frac=0.08, random_state=RANDOM_STATE
        )
    train = data[data.split == "train"].reset_index(drop=True)
    val = data[data.split == "val"].reset_index(drop=True)
    test = data[data.split == "test"].reset_index(drop=True)
    log(f"train={len(train)} val={len(val)} test={len(test)}")

    ablation_rows, config = run_ablation(train, val)
    log(f"selected feature config: {config}")
    cv_results = run_cv(train, config)

    log("fitting final feature pipeline on the full training split")
    start = time.perf_counter()
    pipeline = parallel(build_feature_pipeline(config), 3)
    X_train = pipeline.fit_transform(train["text"].tolist())  # noqa: N806
    feature_seconds = time.perf_counter() - start
    X_val = pipeline.transform(val["text"].tolist())  # noqa: N806
    X_test = pipeline.transform(test["text"].tolist())  # noqa: N806
    parallel(pipeline, None)
    y_train, y_val, y_test = train["label"], val["label"], test["label"]
    timing_texts = val["text"].sample(min(200, len(val)), random_state=RANDOM_STATE).tolist()

    comparison, fitted, titles, test_curves = {}, {}, {}, {}
    for spec in MODEL_SPECS:
        params = cv_results[spec.key]["best"]["params"]
        start = time.perf_counter()
        clf = fit_classifier(spec, params, X_train, y_train)
        train_seconds = time.perf_counter() - start
        val_scores, test_scores = raw_scores(clf, X_val), raw_scores(clf, X_test)
        comparison[spec.key] = {
            "title": spec.title,
            "params": params,
            "cv": {
                k: cv_results[spec.key]["best"][k] for k in ("f1_mean", "f1_std", "pr_auc_mean")
            },
            "val": binary_metrics(y_val, clf.predict(X_val), val_scores),
            "test": binary_metrics(y_test, clf.predict(X_test), test_scores),
            "classifier_train_seconds": round(train_seconds, 2),
            "predict_ms_per_message": round(per_message_ms(pipeline, clf, timing_texts), 2),
        }
        fitted[spec.key], titles[spec.key] = clf, spec.title
        test_curves[spec.key] = (y_test.to_numpy(), test_scores)
        log(
            f"{spec.key}: val F1={comparison[spec.key]['val']['f1']:.4f} "
            f"test F1={comparison[spec.key]['test']['f1']:.4f} fit={train_seconds:.1f}s"
        )

    final_key = max(
        comparison, key=lambda k: (comparison[k]["val"]["f1"], comparison[k]["val"]["recall"])
    )
    final_spec = next(s for s in MODEL_SPECS if s.key == final_key)
    final_clf = fitted[final_key]
    log(f"final model (by validation F1): {final_key}")

    calibrator = CalibratedClassifierCV(FrozenEstimator(final_clf), method="sigmoid")
    calibrator.fit(X_val, y_val)
    val_proba = calibrator.predict_proba(X_val)[:, 1]
    thresholds = select_risk_thresholds(y_val, val_proba)
    test_proba = calibrator.predict_proba(X_test)[:, 1]
    test_pred = (test_proba >= thresholds["decision"]).astype(int)
    final_test = binary_metrics(y_test, test_pred, test_proba, probabilities=test_proba)
    final_val = binary_metrics(
        y_val, (val_proba >= thresholds["decision"]).astype(int), val_proba, probabilities=val_proba
    )
    uncalibrated = (
        final_clf.predict_proba(X_test)[:, 1] if hasattr(final_clf, "predict_proba") else None
    )
    levels = [risk_level(p, thresholds) for p in test_proba]
    test = test.assign(proba=test_proba, pred=test_pred, risk=levels)
    risk_table = {
        lvl: {
            "legitimate": int(((test.risk == lvl) & (test.label == 0)).sum()),
            "phishing": int(((test.risk == lvl) & (test.label == 1)).sum()),
        }
        for lvl in ("low", "medium", "high")
    }
    log(
        f"final test (calibrated, threshold {thresholds['decision']:.3f}): "
        f"F1={final_test['f1']:.4f} P={final_test['precision']:.4f} R={final_test['recall']:.4f}"
    )

    errors = {
        "false_positives": [
            {
                "id": int(r.id),
                "source": r.source,
                "probability": round(float(r.proba), 4),
                "snippet": snippet(r.text),
            }
            for r in test[(test.pred == 1) & (test.label == 0)]
            .sort_values("proba", ascending=False)
            .itertuples()
        ][:30],
        "false_negatives": [
            {
                "id": int(r.id),
                "source": r.source,
                "probability": round(float(r.proba), 4),
                "snippet": snippet(r.text),
            }
            for r in test[(test.pred == 0) & (test.label == 1)].sort_values("proba").itertuples()
        ][:30],
    }

    names = feature_names(pipeline)
    global_top = {"phishing": [], "legitimate": []}
    params_linear = linear_parameters(final_clf)
    if params_linear is not None:
        weights = params_linear[0]
        order = np.argsort(weights)
        word_mask = np.array([n.startswith(("word:", "stat:")) for n in names])
        pos = [i for i in order[::-1] if word_mask[i]][:20]
        neg = [i for i in order if word_mask[i]][:20]
        global_top["phishing"] = [(humanize(names[i])[1], float(weights[i])) for i in pos]
        global_top["legitimate"] = [(humanize(names[i])[1], float(weights[i])) for i in neg]

    final_report = {
        "model_key": final_key,
        "title": final_spec.title,
        "params": comparison[final_key]["params"],
        "selection_rule": "max validation F1 (tie-break: validation recall)",
        "calibration": "sigmoid (Platt) on validation split, FrozenEstimator",
        "thresholds": thresholds,
        "val_calibrated": final_val,
        "test_calibrated": final_test,
        "test_uncalibrated_brier": (
            float(np.mean((uncalibrated - y_test) ** 2)) if uncalibrated is not None else None
        ),
        "test_risk_distribution": risk_table,
        "test_by_source": group_metrics(test, "source"),
        "test_by_channel": group_metrics(test, "channel"),
        "end_to_end_ms_per_message": round(per_message_ms(pipeline, calibrator, timing_texts), 2),
        "feature_extraction_fit_seconds": round(feature_seconds, 1),
        "n_features": int(X_train.shape[1]),
        "global_top_features": global_top,
    }

    if metrics_dir is None:
        log("quick run: outputs not saved")
        print(json.dumps({k: comparison[k]["test"]["f1"] for k in comparison}, indent=1))
        return 0

    metrics_dir.mkdir(parents=True, exist_ok=True)
    dataset_hash = sha256_file(DATASET)[:12]
    generated = datetime.now(UTC).isoformat(timespec="seconds")
    common = {
        "generated_at": generated,
        "dataset_sha256_12": dataset_hash,
        "environment": environment(),
    }

    def dump(name: str, payload: dict) -> None:
        (metrics_dir / name).write_text(
            json.dumps({**common, **payload}, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    dump(
        "ablation.json",
        {
            "ablation_model": f"LogisticRegression(alpha={ABLATION_ALPHA})",
            "selected_config": config.to_dict(),
            "rows": ablation_rows,
        },
    )
    dump("cv_results.json", {"folds": CV_FOLDS, "results": cv_results})
    dump(
        "model_comparison.json",
        {"feature_config": config.to_dict(), "models": comparison, "final_model": final_key},
    )
    dump("final_model.json", final_report)
    dump("error_analysis.json", errors)

    plots.ablation_plot(ablation_rows, figures_dir / "ablation.png")
    plots.metric_comparison(comparison, titles, figures_dir / "model_comparison_test.png")
    plots.metric_comparison(
        comparison, titles, figures_dir / "model_comparison_val.png", split="val"
    )
    plots.confusion_matrices(comparison, titles, figures_dir / "confusion_matrices_test.png")
    plots.roc_pr_curves(test_curves, titles, figures_dir / "roc_pr_curves_test.png")
    plots.calibration_plot(
        y_test,
        uncalibrated,
        test_proba,
        figures_dir / "calibration_test.png",
        f"Калибровка: {final_spec.title} (тест)",
    )
    plots.risk_distribution(y_test, levels, figures_dir / "risk_levels_test.png")
    if global_top["phishing"]:
        plots.top_features(
            global_top["phishing"][:15],
            global_top["legitimate"][:15],
            figures_dir / "top_features.png",
            f"Наиболее значимые признаки: {final_spec.title}",
        )

    card = save_artifacts(
        models_dir,
        pipeline,
        final_clf,
        calibrator,
        {
            "name": "PhishGuard AI phishing classifier",
            "model_version": MODEL_VERSION,
            "model_key": final_key,
            "algorithm": final_spec.title,
            "params": comparison[final_key]["params"],
            "feature_config": config.to_dict(),
            "n_features": int(X_train.shape[1]),
            "thresholds": thresholds,
            "calibration": final_report["calibration"],
            "trained_at": generated,
            "dataset": {
                "sha256_12": dataset_hash,
                "train": len(train),
                "val": len(val),
                "test": len(test),
                "languages": ["en"],
            },
            "metrics_test": {
                k: final_test[k]
                for k in (
                    "accuracy",
                    "precision",
                    "recall",
                    "f1",
                    "roc_auc",
                    "pr_auc",
                    "brier_score",
                )
            },
            "environment": environment(),
        },
    )
    artifact_path = models_dir / ARTIFACT_NAME
    log(f"saved {artifact_path} ({artifact_path.stat().st_size / 1e6:.1f} MB) and model card")
    digest = hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()[:12]
    log(f"model card digest {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
