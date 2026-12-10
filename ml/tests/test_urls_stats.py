import pytest

from ml.features.stats import STAT_FEATURE_NAMES, TextStatsTransformer, message_stats
from ml.features.urls import analyze_url


@pytest.mark.parametrize(
    ("url", "attribute"),
    [
        ("https://bit.ly/x1", "is_shortener"),
        ("http://192.168.10.5/login", "is_ip_address"),
        ("http://xn--pypal-4ve.com", "has_punycode_or_unicode"),
        ("https://secure-update.xyz/a", "suspicious_tld"),
        ("http://bank.com@evil.example/", "has_at_symbol"),
        ("http://a.b.c.d.example.com", "many_subdomains"),
    ],
)
def test_risky_url_attributes(url, attribute):
    info = analyze_url(url)
    assert getattr(info, attribute) is True
    assert info.is_risky


def test_ordinary_url_is_not_risky():
    info = analyze_url("https://www.example.com/news")
    assert not info.is_risky
    assert info.host == "www.example.com"


def test_message_stats_values():
    stats = dict(
        zip(STAT_FEATURE_NAMES, message_stats("URGENT!!! Visit bit.ly/x now $"), strict=True)
    )
    assert stats["url_count"] == 1
    assert stats["has_shortened_url"] == 1
    assert stats["exclamation_count"] == 3
    assert stats["currency_symbol_count"] == 1
    assert stats["uppercase_ratio"] > 0.3


def test_stats_transformer_shape():
    matrix = TextStatsTransformer().fit_transform(["hello", "world http://x.com"])
    assert matrix.shape == (2, len(STAT_FEATURE_NAMES))
