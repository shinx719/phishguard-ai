from ml.preprocessing.text import (
    basic_clean,
    detect_script_language,
    find_emails,
    find_urls,
    normalize_text,
    truncate_texts,
)


def test_normalize_replaces_urls_emails_numbers_and_currency():
    text = "Pay $500 at https://secure-login.example.com/verify?id=7 or mail admin@example.org"
    result = normalize_text(text)
    assert "urltoken" in result
    assert "emailtoken" in result
    assert "currencytoken" in result
    assert "numtoken" in result
    assert "example.org" not in result and "500" not in result


def test_normalize_lowercases_and_collapses_whitespace():
    assert normalize_text("  VERIFY\n\n   Your\tACCOUNT  ") == "verify your account"


def test_html_is_stripped_and_entities_decoded():
    html = "<html><style>p{}</style><p>Hello&nbsp;<b>user</b> &amp; friends</p><script>x()</script>"
    assert basic_clean(html).split() == ["Hello", "user", "&", "friends"]


def test_plain_text_with_angle_brackets_is_kept():
    assert basic_clean("2 < 3 and 5 > 4") == "2 < 3 and 5 > 4"


def test_unicode_nfkc_and_zero_width_removed():
    assert basic_clean("ｐａｙｐａｌ​") == "paypal"


def test_find_urls_strips_trailing_punctuation_and_skips_emails():
    text = "Go to http://bit.ly/abc. Contact me@mail.com or visit www.example.com!"
    urls = [s.text for s in find_urls(text)]
    assert urls == ["http://bit.ly/abc", "www.example.com"]
    for span in find_urls(text):
        assert text[span.start : span.end] == span.text


def test_find_bare_domain_and_emails():
    assert [s.text for s in find_urls("login at secure-bank.top now")] == ["secure-bank.top"]
    assert [s.text for s in find_emails("write to a.b+c@sub.example.co")] == [
        "a.b+c@sub.example.co"
    ]


def test_detect_script_language():
    assert detect_script_language("Ваша карта заблокирована") == "ru"
    assert detect_script_language("Your account is locked") == "en"
    assert detect_script_language("Ваш account заблокирован, verify now please") == "mixed"
    assert detect_script_language("12345 !!!") == "unknown"
    # links and addresses do not turn a Russian message into "mixed"
    assert (
        detect_script_language("Карта заблокирована: https://secure-bank-login.example.com/verify")
        == "ru"
    )


def test_truncate_texts():
    assert [len(t) for t in truncate_texts(["a" * 6000, "b"])] == [5000, 1]
