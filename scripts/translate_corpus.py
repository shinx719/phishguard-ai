"""Machine-translate a stratified sample of the English corpus into Russian, locally.

Usage: uv run --group nlp python scripts/translate_corpus.py [--limit N] [--beams 2]
Input:  data/processed/dataset.csv          (built by scripts/prepare_data.py)
Output: data/interim/translated_ru.csv      (resumable: finished rows are kept between runs)

Every translated row keeps the id, label, source, channel, near-duplicate group and split of
its English original, so an original and its translation always fall into the same split.
Translation runs on this machine with Helsinki-NLP/opus-mt-en-ru (Apache-2.0); no text is sent
to external services. URLs and e-mail addresses are copied verbatim, never translated or opened.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ml.preprocessing.text import basic_clean, find_emails, find_urls  # noqa: E402

DATASET = ROOT / "data" / "processed" / "dataset.csv"
OUT = ROOT / "data" / "interim" / "translated_ru.csv"
MT_MODEL = "Helsinki-NLP/opus-mt-en-ru"
MT_REVISION = "bb09c99d180016eac6819df3dae68edb1690fdee"
SEED = 42
# Only the beginning of a message is translated: openings carry the lure, and long e-mails
# (Enron threads, signatures) would dominate translation time without adding signal.
MAX_SOURCE_CHARS = 1000
MAX_WORDS_PER_SEGMENT = 60
BATCH_SIZE = 64
MAX_INPUT_TOKENS = 128
# Messages sampled per source (capped by availability); split proportions follow the EN split.
SAMPLE_PER_SOURCE = {
    "nazario": 1533,
    "nigerian_fraud": 1500,
    "sms_smishing_1": 454,
    "enron_ham": 1800,
    "spamassassin_ham": 1000,
    "nazario_5_legit": 600,
    "nigerian_5_legit": 600,
    "sms_smishing_0": 1000,
}
COLUMNS = ["en_id", "text", "text_en", "label", "source", "channel", "group", "split"]

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_LETTERS_RE = re.compile(r"[A-Za-z]{2,}")
_WORD_RE = re.compile(r"[\"'(«]*[A-Za-z][A-Za-z'’-]{0,20}[.,;:!?)\"'»]*")


def sample(data: pd.DataFrame) -> pd.DataFrame:
    """Deterministic sample per source (SMS split by label), stratified by split."""
    key = data["source"].where(
        data["source"] != "sms_smishing", "sms_smishing_" + data["label"].astype(str)
    )
    parts = []
    for name, n in SAMPLE_PER_SOURCE.items():
        rows = data[key == name]
        frac = min(1.0, n / len(rows))
        parts.append(rows.groupby("split", group_keys=False).sample(frac=frac, random_state=SEED))
    return pd.concat(parts).sort_values("id").reset_index(drop=True)


def cut(text: str) -> str:
    """Clean HTML and keep roughly the first MAX_SOURCE_CHARS characters, ending on a sentence."""
    text = basic_clean(text).strip()
    if len(text) <= MAX_SOURCE_CHARS:
        return text
    head = text[:MAX_SOURCE_CHARS]
    stop = max(head.rfind(". "), head.rfind("! "), head.rfind("? "), head.rfind("\n"))
    return head[: stop + 1] if stop > MAX_SOURCE_CHARS // 2 else head


def is_natural(piece: str) -> bool:
    """Prose worth translating: at least half of the tokens are ordinary words.

    Encoded strings, MIME headers and code are copied verbatim: the translation model only
    loops on them, and they carry no language-specific signal.
    """
    words = piece.split()
    plain = sum(1 for w in words if _WORD_RE.fullmatch(w))
    return bool(_LETTERS_RE.search(piece)) and plain >= 0.5 * len(words)


def segments(text: str) -> list[tuple[str, bool]]:
    """Split into (piece, translatable) parts; URLs, e-mails and letterless parts stay verbatim."""
    out: list[tuple[str, bool]] = []
    keep = sorted(
        [(s.start, s.end) for s in find_urls(text)] + [(s.start, s.end) for s in find_emails(text)]
    )
    pos, chunks = 0, []
    for s, e in keep:
        if s < pos:
            continue
        chunks += [(text[pos:s], True), (text[s:e], False)]
        pos = e
    chunks.append((text[pos:], True))
    for chunk, translatable in chunks:
        if not translatable:
            out.append((chunk, False))
            continue
        for sentence in _SENTENCE_RE.split(chunk):
            words = sentence.split()
            for j in range(0, len(words), MAX_WORDS_PER_SEGMENT):
                piece = " ".join(words[j : j + MAX_WORDS_PER_SEGMENT])
                if piece:
                    out.append((piece, is_natural(piece)))
    return out


def translate_all(pieces: list[str], beams: int) -> dict[str, str]:
    import torch
    from transformers import MarianMTModel, MarianTokenizer

    torch.manual_seed(SEED)
    tokenizer = MarianTokenizer.from_pretrained(MT_MODEL, revision=MT_REVISION)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = MarianMTModel.from_pretrained(MT_MODEL, revision=MT_REVISION).eval().to(device)
    unique = sorted(set(pieces), key=len)
    result: dict[str, str] = {}
    start = time.time()
    with torch.inference_mode():
        for b in range(0, len(unique), BATCH_SIZE):
            batch = unique[b : b + BATCH_SIZE]
            enc = tokenizer(
                batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=MAX_INPUT_TOKENS,
            ).to(device)
            # Russian output is rarely more than ~1.5x the source in tokens; the cap stops
            # degenerate repetition loops, which otherwise dominate generation time.
            limit = int(enc["input_ids"].shape[1] * 1.6) + 10
            out = model.generate(
                **enc, num_beams=beams, max_new_tokens=limit, repetition_penalty=1.2
            )
            result.update(
                zip(batch, tokenizer.batch_decode(out, skip_special_tokens=True), strict=True)
            )
            if (b // BATCH_SIZE) % 50 == 0:
                done = b + len(batch)
                rate = done / max(time.time() - start, 1e-6)
                print(f"  {done}/{len(unique)} segments, {rate:.1f}/s", flush=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit", type=int, default=0, help="translate only N messages (smoke test)"
    )
    parser.add_argument("--beams", type=int, default=2)
    parser.add_argument("--chunk", type=int, default=500, help="messages per checkpoint")
    args = parser.parse_args()

    data = pd.read_csv(DATASET)
    todo = sample(data)
    if args.limit:
        todo = todo.head(args.limit)
    done = pd.read_csv(OUT) if OUT.exists() else pd.DataFrame(columns=COLUMNS)
    todo = todo[~todo["id"].isin(done["en_id"])]
    print(f"sampled {len(todo) + len(done)} messages, {len(done)} already translated")
    OUT.parent.mkdir(parents=True, exist_ok=True)

    for c in range(0, len(todo), args.chunk):
        chunk = todo.iloc[c : c + args.chunk]
        texts = [cut(t) for t in chunk["text"]]
        parts = [segments(t) for t in texts]
        mapping = translate_all([p for ps in parts for p, ok in ps if ok], args.beams)
        rows = pd.DataFrame(
            {
                "en_id": chunk["id"].to_numpy(),
                "text": [" ".join(mapping[p] if ok else p for p, ok in ps) for ps in parts],
                "text_en": texts,
                "label": chunk["label"].to_numpy(),
                "source": chunk["source"].to_numpy(),
                "channel": chunk["channel"].to_numpy(),
                "group": chunk["group"].to_numpy(),
                "split": chunk["split"].to_numpy(),
            }
        )
        done = pd.concat([done, rows], ignore_index=True)
        done[COLUMNS].to_csv(OUT, index=False)
        print(f"checkpoint: {len(done)} messages translated", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
