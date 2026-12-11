"""Feature extraction pipeline: word TF-IDF + char TF-IDF + scaled message statistics."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer, MinMaxScaler

from ml.features.stats import TextStatsTransformer
from ml.preprocessing.text import lowercase_only, normalize_text, truncate_texts

PREPROCESSORS = {"normalized": normalize_text, "lowercase": lowercase_only}


@dataclass(frozen=True)
class FeatureConfig:
    preprocessing: str = "normalized"  # key of PREPROCESSORS
    stop_words: str | None = None  # None or "english"
    word_ngram_max: int = 2
    word_max_features: int = 100_000
    use_word: bool = True
    use_char: bool = True
    char_max_features: int = 100_000
    use_stats: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


def build_feature_pipeline(config: FeatureConfig | None = None) -> Pipeline:
    """Build an unfitted pipeline mapping raw texts to a sparse non-negative matrix.

    All parts produce non-negative values, so the output is valid for Naive Bayes too.
    """
    config = config or FeatureConfig()
    preprocessor = PREPROCESSORS[config.preprocessing]
    parts: list[tuple[str, object]] = []
    if config.use_word:
        parts.append(
            (
                "word",
                TfidfVectorizer(
                    preprocessor=preprocessor,
                    ngram_range=(1, config.word_ngram_max),
                    min_df=2,
                    max_df=0.95,
                    sublinear_tf=True,
                    max_features=config.word_max_features,
                    stop_words=config.stop_words,
                    dtype=np.float32,
                ),
            )
        )
    if config.use_char:
        parts.append(
            (
                "char",
                TfidfVectorizer(
                    preprocessor=preprocessor,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=3,
                    sublinear_tf=True,
                    max_features=config.char_max_features,
                    dtype=np.float32,
                ),
            )
        )
    if config.use_stats:
        parts.append(
            (
                "stats",
                Pipeline([("extract", TextStatsTransformer()), ("scale", MinMaxScaler(clip=True))]),
            )
        )
    return Pipeline(
        [
            ("truncate", FunctionTransformer(truncate_texts)),
            ("union", FeatureUnion(parts)),
        ]
    )


def feature_names(pipeline: Pipeline) -> np.ndarray:
    """Feature names prefixed by block: 'word:…', 'char:…', 'stat:…'."""
    union: FeatureUnion = pipeline.named_steps["union"]
    names: list[str] = []
    for name, transformer in union.transformer_list:
        if name == "stats":
            names.extend(transformer.named_steps["extract"].get_feature_names_out())
        else:
            names.extend(f"{name}:{n}" for n in transformer.get_feature_names_out())
    return np.asarray(names, dtype=object)
