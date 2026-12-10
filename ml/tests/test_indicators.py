from ml.features.indicators import detect_indicators
from ml.preprocessing.text import basic_clean


def ids(text):
    return {d.id for d in detect_indicators(text)}


def test_english_phishing_indicators():
    text = (
        "Dear customer, your account has been suspended. Verify your account within 24 hours "
        "by clicking here: http://bit.ly/secure-bank and enter your password."
    )
    found = ids(text)
    assert {
        "generic_greeting",
        "threat",
        "credential_request",
        "urgency",
        "url_present",
        "url_shortener",
    } <= found


def test_russian_phishing_indicators():
    text = (
        "Уважаемый клиент! Служба безопасности банка: ваша карта заблокирована. "
        "Срочно перейдите по ссылке http://sber-secure.top и введите код из СМС."
    )
    found = ids(text)
    assert {
        "generic_greeting",
        "threat",
        "urgency",
        "call_to_action",
        "credential_request",
        "url_suspicious_tld",
        "impersonation",
    } <= found


def test_benign_message_has_no_indicators():
    assert ids("Hi Anna, see you at lunch tomorrow. Bring the slides please.") == set()


def test_spans_point_to_cleaned_text():
    text = "<p>Your PASSWORD expires today</p>"
    cleaned = basic_clean(text)
    for indicator in detect_indicators(text):
        for match in indicator.matches:
            assert cleaned[match.start : match.end] == match.text


def test_indicators_sorted_by_severity():
    severities = [
        d.severity
        for d in detect_indicators(
            "Dear customer, send your password via http://bit.ly/x, it is urgent"
        )
    ]
    order = {"high": 0, "medium": 1, "low": 2}
    assert severities == sorted(severities, key=order.get)


def test_style_indicators():
    found = ids("WINNER WINNER YOU HAVE BEEN SELECTED FOR A HUGE PRIZE!!!")
    assert {"excessive_caps", "excessive_exclamation", "reward"} <= found
