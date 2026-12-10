"""Heuristic phishing indicators (EN + RU) with character spans for highlighting.

Indicators are an explanation layer that is reported *separately* from the ML model:
a single indicator never decides the class on its own (see docs/DECISIONS.md).
All URL checks are static; links are never opened.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ml.features.urls import analyze_url
from ml.preprocessing.text import basic_clean, find_urls

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2}


@dataclass(frozen=True)
class IndicatorRule:
    id: str
    category: str  # "url" | "content" | "style"
    severity: str  # "low" | "medium" | "high"
    title: str
    description: str
    pattern: re.Pattern | None = None


@dataclass
class IndicatorMatch:
    start: int
    end: int
    text: str


@dataclass
class DetectedIndicator:
    id: str
    category: str
    severity: str
    title: str
    description: str
    matches: list[IndicatorMatch] = field(default_factory=list)


def _rx(*alternatives: str) -> re.Pattern:
    return re.compile("|".join(f"(?:{a})" for a in alternatives), re.IGNORECASE | re.UNICODE)


CONTENT_RULES: tuple[IndicatorRule, ...] = (
    IndicatorRule(
        "credential_request",
        "content",
        "high",
        "Запрос конфиденциальных данных",
        "Сообщение просит пароль, код подтверждения, данные карты или подтвердить учётную "
        "запись. Легитимные организации не запрашивают такие данные по почте или SMS.",
        _rx(
            r"\bpass(?:word|code)s?\b",
            r"\bpin(?:\s*code)?\b",
            r"\bcvv2?\b",
            r"\bcvc\b",
            r"\b(?:verification|security|one[- ]time|otp|confirmation)\s+code\b",
            r"\b(?:verify|confirm|validate|update)\s+your\s+(?:account|identity|details|"
            r"information|password|credentials|billing)\b",
            r"\b(?:card|account)\s+number\b",
            r"\bsocial\s+security\b",
            r"\bbank\s+details\b",
            r"\blog\s?in\s+(?:details|credentials)\b",
            r"парол\w*",
            r"пин-?код\w*",
            r"\bкод\w*\s+(?:из\s+смс|подтвержден\w*)",
            r"номер\w*\s+карт\w*",
            r"данн\w+\s+карт\w*",
            r"реквизит\w*",
            r"подтверд\w+\s+(?:личност\w*|данн\w*|аккаунт\w*|учётн\w*|учетн\w*)",
            r"паспортн\w+\s+данн\w*",
            r"\bсмс-?код\w*",
        ),
    ),
    IndicatorRule(
        "urgency",
        "content",
        "medium",
        "Искусственная срочность",
        "Сообщение торопит получателя (немедленно, в течение N часов, последний шанс), "
        "чтобы не оставить времени на проверку.",
        _rx(
            r"\burgent(?:ly)?\b",
            r"\bimmediately\b",
            r"\bas soon as possible\b",
            r"\basap\b",
            r"\bwithin\s+\d+\s+(?:hours?|minutes?|days?)\b",
            r"\bact now\b",
            r"\b(?:final|last)\s+(?:notice|warning|chance|reminder)\b",
            r"\bexpires?\s+(?:today|soon|in)\b",
            r"\blimited\s+time\b",
            r"\bright away\b",
            r"\bсрочн\w*",
            r"\bнемедленн\w*",
            r"в\s+течени[ие]\s+\d+\s+(?:час|минут|сут|дн)\w*",
            r"последн\w+\s+(?:предупреждени\w*|шанс\w*|напоминани\w*)",
            r"\bистекает\b",
            r"как\s+можно\s+скорее",
            r"сегодня\s+же",
        ),
    ),
    IndicatorRule(
        "threat",
        "content",
        "medium",
        "Запугивание и угрозы",
        "Сообщение угрожает блокировкой, закрытием счёта, штрафом или судом, "
        "чтобы вызвать страх и необдуманные действия.",
        _rx(
            r"\b(?:suspend|deactivat|terminat|restrict)\w*",
            r"\b(?:locked|blocked|disabled)\b",
            r"\bunauthori[sz]ed\b",
            r"\bunusual\s+(?:activity|sign[- ]in|login)\b",
            r"\bsuspicious\s+(?:activity|login|transaction)\b",
            r"\blegal\s+action\b",
            r"\bpenalt(?:y|ies)\b",
            r"\barrest\b",
            r"заблокирова\w*",
            r"блокировк\w*",
            r"приостановл\w*",
            r"\bотключ\w*",
            r"несанкционирова\w*",
            r"подозрительн\w+\s+(?:активност\w*|операци\w*|вход\w*)",
            r"\bштраф\w*",
            r"\bсудебн\w*",
            r"уголовн\w*",
        ),
    ),
    IndicatorRule(
        "reward",
        "content",
        "medium",
        "Обещание выигрыша или выплаты",
        "Сообщение обещает приз, выигрыш, компенсацию или крупную сумму денег — "
        "типичная приманка мошенников.",
        _rx(
            r"\byou(?:'ve| have)?\s+(?:won|been selected)\b",
            r"\bwinner\b",
            r"\bprize\b",
            r"\blotter(?:y|ies)\b",
            r"\bjackpot\b",
            r"\bcash\s+(?:prize|reward|bonus)\b",
            r"\bfree\s+(?:gift|money|iphone|voucher)\b",
            r"\bclaim\s+your\b",
            r"\binheritance\b",
            r"\b(?:million|billion)\s+(?:us\s+)?(?:dollars|usd|pounds)\b",
            r"\bcompensation\b",
            r"\brefund\b",
            r"выигра\w*",
            r"выигрыш\w*",
            r"победител\w*",
            r"\bприз\w*",
            r"компенсац\w*",
            r"возврат\w*\s+(?:средств|налог\w*|денег)",
            r"наследств\w*",
            r"\bбонус\w*",
            r"\bподар(?:ок|ки|ка)\b",
        ),
    ),
    IndicatorRule(
        "call_to_action",
        "content",
        "medium",
        "Призыв перейти по ссылке или выполнить действие",
        "Сообщение побуждает нажать на ссылку, открыть вложение, войти в аккаунт "
        "или позвонить. Само по себе это не признак фишинга, но вместе с другими "
        "признаками повышает риск.",
        _rx(
            r"\bclick\s+(?:here|the\s+link|below|on\s+the\s+link)\b",
            r"\b(?:follow|tap|use)\s+the\s+link\b",
            r"\blog\s?in\s+(?:here|now|to)\b",
            r"\bsign\s+in\s+(?:here|now|to)\b",
            r"\bopen\s+the\s+attach\w*",
            r"\bdownload\s+the\s+attach\w*",
            r"\bcall\s+(?:now|us|this number)\b",
            r"\breply\s+with\b",
            r"перейдите\s+по\s+ссылке",
            r"пройдите\s+по\s+ссылке",
            r"\bнажмите\b",
            r"\bвойдите\b",
            r"обновите\s+(?:данные|информацию)",
            r"откройте\s+вложени\w*",
            r"\bскачайте\b",
            r"\bпозвоните\b",
            r"\bперезвоните\b",
        ),
    ),
    IndicatorRule(
        "payment_request",
        "content",
        "high",
        "Просьба перевести деньги",
        "Сообщение просит оплатить комиссию, сделать перевод, купить подарочные карты "
        "или криптовалюту.",
        _rx(
            r"\bwire\s+transfer\b",
            r"\bwestern\s+union\b",
            r"\bmoneygram\b",
            r"\bbitcoin\b",
            r"\bgift\s+cards?\b",
            r"\bsend\s+(?:the\s+)?money\b",
            r"\b(?:processing|transfer|release|clearance)\s+fee\b",
            r"\badvance\s+fee\b",
            r"переведите",
            r"\bоплатите\b",
            r"предоплат\w*",
            r"\bкомисси\w*",
            r"биткоин\w*",
            r"криптовалют\w*",
            r"подарочн\w+\s+карт\w*",
        ),
    ),
    IndicatorRule(
        "impersonation",
        "content",
        "low",
        "Упоминание организации или службы",
        "Сообщение ссылается на банк, госорган, службу поддержки или известный сервис. "
        "Мошенники часто выдают себя за такие организации — проверьте отправителя "
        "через официальный канал.",
        _rx(
            r"\bbank(?:ing)?\b",
            r"\bpaypal\b",
            r"\bapple\s+id\b",
            r"\bmicrosoft\b",
            r"\bamazon\b",
            r"\bnetflix\b",
            r"\birs\b",
            r"\btax\s+(?:office|department|refund)\b",
            r"\b(?:security|support|account|billing|it)\s+(?:team|department)\b",
            r"\bhelp\s?desk\b",
            r"\badministrator\b",
            r"\bcustomer\s+service\b",
            r"\b(?:dhl|fedex|ups|usps)\b",
            r"\bбанк\w*",
            r"\bсбер\w*",
            r"госуслуг\w*",
            r"налогов\w+",
            r"\bфнс\b",
            r"служб\w+\s+(?:безопасности|поддержки)",
            r"администрац\w*",
            r"администратор\w*",
            r"почт\w+\s+росси\w*",
            r"\bкурьер\w*",
            r"\bполици\w*",
            r"\bмвд\b",
        ),
    ),
    IndicatorRule(
        "generic_greeting",
        "content",
        "low",
        "Безличное обращение",
        "Обращение «Уважаемый клиент», «Dear customer» без имени характерно для массовых "
        "рассылок, в том числе фишинговых.",
        _rx(
            r"\bdear\s+(?:customer|user|client|member|account\s+holder|sir|madam|valued|"
            r"friend|beneficiary)\b",
            r"уважаем\w+\s+(?:клиент\w*|пользовател\w*|абонент\w*|владел\w*)",
        ),
    ),
)

URL_RULES: dict[str, IndicatorRule] = {
    "url_present": IndicatorRule(
        "url_present",
        "url",
        "low",
        "Сообщение содержит ссылку",
        "В тексте есть ссылка. Не переходите по ней, не убедившись в адресе: "
        "ссылки в фишинге ведут на поддельные страницы входа.",
    ),
    "url_shortener": IndicatorRule(
        "url_shortener",
        "url",
        "high",
        "Сокращённая ссылка",
        "Сервис сокращения ссылок скрывает реальный адрес назначения.",
    ),
    "url_ip_address": IndicatorRule(
        "url_ip_address",
        "url",
        "high",
        "Ссылка на IP-адрес",
        "Ссылка ведёт на IP-адрес вместо доменного имени — легитимные сервисы так не делают.",
    ),
    "url_punycode": IndicatorRule(
        "url_punycode",
        "url",
        "high",
        "Домен с нестандартными символами",
        "Домен содержит punycode (xn--) или не-ASCII символы: возможна подмена похожими "
        "буквами (гомоглифы).",
    ),
    "url_suspicious_tld": IndicatorRule(
        "url_suspicious_tld",
        "url",
        "medium",
        "Подозрительная доменная зона",
        "Домен в зоне, которая часто используется для мошеннических сайтов из-за "
        "дешёвой регистрации.",
    ),
    "url_at_symbol": IndicatorRule(
        "url_at_symbol",
        "url",
        "high",
        "Символ @ в ссылке",
        "Символ @ в адресе позволяет замаскировать реальный домен.",
    ),
    "url_many_subdomains": IndicatorRule(
        "url_many_subdomains",
        "url",
        "medium",
        "Много поддоменов",
        "Длинная цепочка поддоменов может имитировать известный сайт "
        "(например, bank.example.com.attacker.top).",
    ),
}

STYLE_RULES: dict[str, IndicatorRule] = {
    "excessive_caps": IndicatorRule(
        "excessive_caps",
        "style",
        "low",
        "Много заглавных букв",
        "Большая доля текста написана заглавными буквами — приём давления на получателя.",
    ),
    "excessive_exclamation": IndicatorRule(
        "excessive_exclamation",
        "style",
        "low",
        "Много восклицательных знаков",
        "Три и более восклицательных знака — эмоциональное давление.",
    ),
}
_CAPS_WORD_RE = re.compile(r"\b[A-ZА-ЯЁ]{3,}\b")
_EXCLAMATION_RE = re.compile(r"!+")


def _detected(rule: IndicatorRule, matches: list[IndicatorMatch]) -> DetectedIndicator:
    return DetectedIndicator(
        rule.id, rule.category, rule.severity, rule.title, rule.description, matches
    )


def detect_indicators(raw_text: str) -> list[DetectedIndicator]:
    """Detect indicators in the *cleaned* text; spans refer to ``basic_clean(raw_text)``.

    The API returns the cleaned text alongside, so spans are always consistent with it.
    """
    text = basic_clean(raw_text)
    found: list[DetectedIndicator] = []

    url_spans = find_urls(text)
    if url_spans:
        found.append(
            _detected(
                URL_RULES["url_present"],
                [IndicatorMatch(s.start, s.end, s.text) for s in url_spans],
            )
        )
        checks = {
            "url_shortener": lambda u: u.is_shortener,
            "url_ip_address": lambda u: u.is_ip_address,
            "url_punycode": lambda u: u.has_punycode_or_unicode,
            "url_suspicious_tld": lambda u: u.suspicious_tld,
            "url_at_symbol": lambda u: u.has_at_symbol,
            "url_many_subdomains": lambda u: u.many_subdomains,
        }
        infos = [(span, analyze_url(span.text)) for span in url_spans]
        for rule_id, check in checks.items():
            hits = [IndicatorMatch(s.start, s.end, s.text) for s, info in infos if check(info)]
            if hits:
                found.append(_detected(URL_RULES[rule_id], hits))

    for rule in CONTENT_RULES:
        hits = [IndicatorMatch(m.start(), m.end(), m.group()) for m in rule.pattern.finditer(text)]
        if hits:
            found.append(_detected(rule, hits[:20]))

    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) >= 20 and sum(ch.isupper() for ch in letters) / len(letters) > 0.3:
        hits = [IndicatorMatch(m.start(), m.end(), m.group()) for m in _CAPS_WORD_RE.finditer(text)]
        found.append(_detected(STYLE_RULES["excessive_caps"], hits[:20]))
    exclamations = list(_EXCLAMATION_RE.finditer(text))
    if sum(len(m.group()) for m in exclamations) >= 3:
        hits = [IndicatorMatch(m.start(), m.end(), m.group()) for m in exclamations]
        found.append(_detected(STYLE_RULES["excessive_exclamation"], hits[:20]))

    found.sort(key=lambda d: (-SEVERITY_ORDER[d.severity], d.category, d.id))
    return found
