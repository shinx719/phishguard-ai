"""Text normalization shared by training and inference.

The raw text is never modified in place: callers keep the original string for
indicator analysis and highlighting, and only the model sees the normalized form.
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass

# Model input is truncated to bound feature-extraction cost; 5000 chars covers
# the 90th percentile of every source corpus (see docs/DATASETS.md).
MAX_MODEL_CHARS = 5000

EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", re.UNICODE)
_URL_TLDS = (
    "com|net|org|info|biz|io|co|me|xyz|top|click|link|online|site|live|app|"
    "ly|gl|us|uk|de|ru|su|kz|by|ua|рф|cc|tk|ml|ga|cf|gq|ws|to|in|cn"
)
URL_RE = re.compile(
    r"(?:\b(?:https?|hxxps?)://|\bwww\.)[^\s<>\"'`]+"
    rf"|\b(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:{_URL_TLDS})\b(?:/[^\s<>\"'`]*)?",
    re.IGNORECASE | re.UNICODE,
)
_TRAILING_PUNCT = ".,;:!?)]}>'\""
_HTML_TAG_RE = re.compile(r"<[^>]{1,500}>")
_HTML_BLOCK_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_LOOKS_HTML_RE = re.compile(r"</?[a-z][a-z0-9]*(?:\s[^>]*)?>", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
_CURRENCY_RE = re.compile(r"[$£€₽¥₸]")
_WHITESPACE_RE = re.compile(r"\s+")
_ZERO_WIDTH_RE = re.compile(r"[​-‏⁠﻿]")

# Placeholder tokens keep the *fact* that a URL / e-mail / number was present
# (an important phishing signal) while removing corpus-specific values such as
# honeypot addresses or dates that would otherwise leak the data source.
URL_TOKEN = " urltoken "
EMAIL_TOKEN = " emailtoken "
NUMBER_TOKEN = " numtoken "
CURRENCY_TOKEN = " currencytoken "


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str


def _strip_trailing(match_text: str) -> str:
    return match_text.rstrip(_TRAILING_PUNCT)


def find_emails(text: str) -> list[Span]:
    return [Span(m.start(), m.end(), m.group()) for m in EMAIL_RE.finditer(text)]


def find_urls(text: str) -> list[Span]:
    """Find URLs (with scheme, www. or bare domains with common TLDs), excluding e-mails."""
    email_spans = [(s.start, s.end) for s in find_emails(text)]
    spans: list[Span] = []
    for m in URL_RE.finditer(text):
        if any(s <= m.start() < e for s, e in email_spans):
            continue
        value = _strip_trailing(m.group())
        if value:
            spans.append(Span(m.start(), m.start() + len(value), value))
    return spans


def strip_html(text: str) -> str:
    """Remove HTML markup if present; plain text is returned unchanged except entities."""
    if _LOOKS_HTML_RE.search(text):
        text = _HTML_BLOCK_RE.sub(" ", text)
        text = _HTML_TAG_RE.sub(" ", text)
    return html.unescape(text)


def basic_clean(text: str) -> str:
    """Unicode NFKC, zero-width removal, HTML stripping. Preserves case and content."""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH_RE.sub("", text)
    return strip_html(text)


def normalize_text(text: str) -> str:
    """Model-facing normalization: clean, lowercase, replace URLs/e-mails/numbers by tokens."""
    text = basic_clean(text)
    text = EMAIL_RE.sub(EMAIL_TOKEN, text)
    text = URL_RE.sub(URL_TOKEN, text)
    text = _CURRENCY_RE.sub(CURRENCY_TOKEN, text)
    text = _NUMBER_RE.sub(NUMBER_TOKEN, text)
    text = text.lower()
    return _WHITESPACE_RE.sub(" ", text).strip()


def lowercase_only(text: str) -> str:
    """Minimal preprocessing used as an ablation baseline in experiments."""
    return _WHITESPACE_RE.sub(" ", text.lower()).strip()


def truncate(text: str, limit: int = MAX_MODEL_CHARS) -> str:
    return text[:limit]


def truncate_texts(texts) -> list[str]:
    """Vectorised truncation step used at the start of the model pipeline."""
    return [truncate(str(t)) for t in texts]


def detect_script_language(text: str) -> str:
    """Rough language guess by alphabet: 'ru', 'en', 'mixed' or 'unknown'.

    This is a script heuristic, not a language identifier: Latin text is assumed English
    because the Latin-script training corpora are English. URLs and e-mail addresses are
    ignored, so a Russian message with a link is still detected as Russian.
    """
    # Addresses are Latin by construction and say nothing about the message language.
    text = URL_RE.sub(" ", EMAIL_RE.sub(" ", text))
    cyrillic = latin = 0
    for ch in text:
        if not ch.isalpha():
            continue
        if "Ѐ" <= ch <= "ӿ":
            cyrillic += 1
        elif ch.isascii():
            latin += 1
    letters = cyrillic + latin
    if letters < 3:
        return "unknown"
    share = cyrillic / letters
    if share >= 0.7:
        return "ru"
    if share <= 0.3:
        return "en"
    return "mixed"
