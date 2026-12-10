"""Static figures for the experiment report (PNG, matplotlib, Agg backend)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.calibration import calibration_curve  # noqa: E402
from sklearn.metrics import precision_recall_curve, roc_curve  # noqa: E402

# Validated categorical palette, assigned in fixed order (never cycled).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
PHISH = "#ec4647"
LEGIT = "#257de0"

plt.rcParams.update(
    {
        "font.size": 10,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_2,
        "axes.titlecolor": TEXT,
        "axes.titlesize": 11,
        "xtick.color": TEXT_2,
        "ytick.color": TEXT_2,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    }
)


def _save(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def metric_comparison(
    results: dict[str, dict], titles: dict[str, str], path: Path, split: str = "test"
) -> None:
    metrics = ["precision", "recall", "f1", "pr_auc"]
    labels = {"precision": "Precision", "recall": "Recall", "f1": "F1", "pr_auc": "PR-AUC"}
    keys = list(results)
    x = np.arange(len(metrics))
    width = 0.8 / len(keys)
    fig, ax = plt.subplots(figsize=(8, 4))
    for i, key in enumerate(keys):
        values = [results[key][split][m] for m in metrics]
        ax.bar(
            x + i * width - 0.4 + width / 2,
            values,
            width * 0.9,
            color=SERIES[i],
            label=titles[key],
            edgecolor="white",
            linewidth=1,
        )
    ax.set_xticks(x, [labels[m] for m in metrics])
    lows = [results[k][split][m] for k in keys for m in metrics]
    ax.set_ylim(max(0.0, min(lows) - 0.05), 1.0)
    ax.set_ylabel("Значение метрики")
    ax.set_title(
        f"Сравнение моделей на {'тестовой' if split == 'test' else 'валидационной'} выборке"
    )
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False, ncols=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    _save(fig, path)


def confusion_matrices(
    results: dict[str, dict], titles: dict[str, str], path: Path, split: str = "test"
) -> None:
    keys = list(results)
    fig, axes = plt.subplots(1, len(keys), figsize=(3.1 * len(keys), 3.2))
    for ax, key in zip(np.atleast_1d(axes), keys, strict=True):
        cm = results[key][split]["confusion_matrix"]
        matrix = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
        ax.imshow(matrix / matrix.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
        for (r, c), value in np.ndenumerate(matrix):
            share = matrix[r, c] / matrix[r].sum()
            ax.text(
                c,
                r,
                f"{value}\n({share:.1%})",
                ha="center",
                va="center",
                color="white" if share > 0.6 else TEXT,
                fontsize=9,
            )
        ax.set_xticks([0, 1], ["Легит.", "Фишинг"])
        ax.set_yticks([0, 1], ["Легит.", "Фишинг"])
        ax.set_xlabel("Предсказано")
        ax.set_ylabel("Истинный класс")
        ax.set_title(titles[key], fontsize=9)
        ax.grid(False)
    _save(fig, path)


def roc_pr_curves(
    curves: dict[str, tuple[np.ndarray, np.ndarray]], titles: dict[str, str], path: Path
) -> None:
    fig, (ax_roc, ax_pr) = plt.subplots(1, 2, figsize=(10, 4.2))
    for i, (key, (y_true, scores)) in enumerate(curves.items()):
        fpr, tpr, _ = roc_curve(y_true, scores)
        precision, recall, _ = precision_recall_curve(y_true, scores)
        ax_roc.plot(fpr, tpr, color=SERIES[i], linewidth=2, label=titles[key])
        ax_pr.plot(recall, precision, color=SERIES[i], linewidth=2, label=titles[key])
    ax_roc.plot([0, 1], [0, 1], color=TEXT_2, linewidth=1, linestyle="--")
    ax_roc.set(
        xlabel="Доля ложных срабатываний (FPR)",
        ylabel="Полнота (TPR)",
        title="ROC-кривые (тестовая выборка)",
    )
    ax_pr.set(
        xlabel="Полнота (Recall)",
        ylabel="Точность (Precision)",
        title="Precision-Recall кривые (тестовая выборка)",
    )
    ax_pr.legend(frameon=False, loc="lower left", fontsize=8)
    _save(fig, path)


def calibration_plot(y_true, raw_probabilities, calibrated, path: Path, title: str) -> None:
    fig, ax = plt.subplots(figsize=(5, 4.2))
    ax.plot([0, 1], [0, 1], color=TEXT_2, linestyle="--", linewidth=1, label="Идеальная калибровка")
    if raw_probabilities is not None:
        frac, mean = calibration_curve(y_true, raw_probabilities, n_bins=10, strategy="quantile")
        ax.plot(
            mean,
            frac,
            marker="o",
            markersize=5,
            color=SERIES[1],
            linewidth=2,
            label="До калибровки (выход модели)",
        )
    frac, mean = calibration_curve(y_true, calibrated, n_bins=10, strategy="quantile")
    ax.plot(
        mean,
        frac,
        marker="o",
        markersize=5,
        color=SERIES[0],
        linewidth=2,
        label="После калибровки (sigmoid)",
    )
    ax.set(
        xlabel="Предсказанная вероятность фишинга", ylabel="Фактическая доля фишинга", title=title
    )
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    _save(fig, path)


def top_features(
    phishing: list[tuple[str, float]], legitimate: list[tuple[str, float]], path: Path, title: str
) -> None:
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(10, 5))
    for ax, items, color, subtitle in (
        (ax_l, phishing, PHISH, "Признаки фишинга (вес > 0)"),
        (ax_r, legitimate, LEGIT, "Признаки легитимности (вес < 0)"),
    ):
        names = [n for n, _ in items][::-1]
        values = [abs(v) for _, v in items][::-1]
        ax.barh(names, values, color=color, height=0.7)
        ax.set_title(subtitle, fontsize=10)
        ax.set_xlabel("|вес| в модели")
        ax.grid(axis="y", visible=False)
    fig.suptitle(title, color=TEXT)
    _save(fig, path)


def ablation_plot(rows: list[dict], path: Path) -> None:
    names = [r["name"] for r in rows][::-1]
    f1 = [r["val"]["f1"] for r in rows][::-1]
    fig, ax = plt.subplots(figsize=(7, 0.5 * len(rows) + 1.2))
    ax.barh(names, f1, color=SERIES[0], height=0.6)
    for y, value in enumerate(f1):
        ax.text(value, y, f" {value:.4f}", va="center", color=TEXT, fontsize=9)
    ax.set_xlim(max(0.0, min(f1) - 0.05), 1.0)
    ax.set_xlabel("F1 на валидационной выборке (Logistic Regression, alpha=1/16)")
    ax.set_title("Абляция предобработки и признаков")
    ax.grid(axis="y", visible=False)
    _save(fig, path)


def risk_distribution(y_true, levels, path: Path) -> None:
    order = ["low", "medium", "high"]
    titles = {"low": "Низкий", "medium": "Средний", "high": "Высокий"}
    y_true = np.asarray(y_true)
    levels = np.asarray(levels)
    fig, ax = plt.subplots(figsize=(6, 3.5))
    x = np.arange(len(order))
    for offset, label, color, name in (
        (-0.2, 0, LEGIT, "Легитимные"),
        (0.2, 1, PHISH, "Фишинговые"),
    ):
        counts = [int(((levels == lvl) & (y_true == label)).sum()) for lvl in order]
        bars = ax.bar(x + offset, counts, 0.38, color=color, label=name)
        ax.bar_label(bars, padding=2, fontsize=8, color=TEXT)
    ax.set_xticks(x, [titles[o] for o in order])
    ax.set_ylabel("Количество сообщений")
    ax.set_title("Распределение уровней риска (тестовая выборка)")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False)
    _save(fig, path)
