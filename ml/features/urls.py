"""Static URL analysis. URLs are never fetched or resolved."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

URL_SHORTENERS = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "goo.gl",
        "t.co",
        "ow.ly",
        "is.gd",
        "buff.ly",
        "cutt.ly",
        "rebrand.ly",
        "shorturl.at",
        "tiny.cc",
        "rb.gy",
        "clck.ru",
        "t.ly",
        "s.id",
        "v.gd",
        "bitly.com",
        "lnkd.in",
        "qr.ae",
        "u.to",
        "vk.cc",
        "surl.li",
    }
)
# TLDs frequently abused because of free or very cheap registration.
SUSPICIOUS_TLDS = frozenset(
    {"xyz", "top", "tk", "ml", "ga", "cf", "gq", "click", "link", "zip", "mov", "work", "rest"}
)


@dataclass(frozen=True)
class UrlInfo:
    url: str
    host: str
    is_shortener: bool
    is_ip_address: bool
    has_punycode_or_unicode: bool
    suspicious_tld: bool
    has_at_symbol: bool
    insecure_http: bool
    many_subdomains: bool

    @property
    def is_risky(self) -> bool:
        return any(
            (
                self.is_shortener,
                self.is_ip_address,
                self.has_punycode_or_unicode,
                self.suspicious_tld,
                self.has_at_symbol,
                self.many_subdomains,
            )
        )


def analyze_url(url: str) -> UrlInfo:
    candidate = url if "://" in url else f"http://{url}"
    candidate = candidate.replace("hxxp", "http", 1)
    try:
        parts = urlsplit(candidate)
        host = (parts.hostname or "").lower().rstrip(".")
        scheme = parts.scheme.lower()
        netloc = parts.netloc
    except ValueError:
        host, scheme, netloc = "", "", ""
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    labels = [label for label in host.split(".") if label]
    tld = labels[-1] if labels else ""
    bare_host = host[4:] if host.startswith("www.") else host
    return UrlInfo(
        url=url,
        host=host,
        is_shortener=bare_host in URL_SHORTENERS,
        is_ip_address=is_ip,
        has_punycode_or_unicode="xn--" in host or not host.isascii(),
        suspicious_tld=tld in SUSPICIOUS_TLDS,
        has_at_symbol="@" in netloc,
        insecure_http=scheme == "http" and "://" in url,
        many_subdomains=not is_ip and len(labels) >= 5,
    )
