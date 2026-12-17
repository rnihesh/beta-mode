"""Judges a link by its text. Links are never opened."""

import re
from typing import Any
from urllib.parse import urlparse

SHORTENERS = {"bit.ly", "tinyurl.com", "goo.gl", "t.ly", "cutt.ly", "rb.gy", "is.gd"}
CHAT_INVITES = {"t.me", "wa.me", "chat.whatsapp.com", "telegram.me"}
RESERVED = ("gov.in", "nic.in", "bank.in", "rbi.org.in", "sbi")
# Domains these organisations publish themselves. Anything else using their name is a copy.
OFFICIAL = {
    "sbi": ("sbi.co.in", "sbicard.com"),
    "hdfc": ("hdfcbank.com", "hdfc.com", "hdfcsec.com"),
    "icici": ("icicibank.com",),
    "axis": ("axisbank.com", "axisbank.co.in"),
    "kotak": ("kotak.com",),
    "pnb": ("pnbindia.in",),
    "paytm": ("paytm.com", "paytmbank.com", "p.paytm.me"),
    "phonepe": ("phonepe.com",),
    "gpay": ("pay.google.com",),
    "amazon": ("amazon.in", "amazon.com", "amzn.in", "amzn.to"),
    "flipkart": ("flipkart.com", "fkrt.it"),
    "bluedart": ("bluedart.com",),
    "fedex": ("fedex.com",),
    "dhl": ("dhl.com",),
    "delhivery": ("delhivery.com",),
    "dtdc": ("dtdc.in", "dtdc.com"),
    "indiapost": ("indiapost.gov.in",),
    "airtel": ("airtel.in",),
    "jio": ("jio.com",),
    "uidai": ("uidai.gov.in",),
    "lic": ("licindia.in",),
    "irctc": ("irctc.co.in",),
    "naukri": ("naukri.com",),
    "bses": ("bsesdelhi.com",),
    "tatapower": ("tatapower.com", "tatapower-ddl.com"),
    "bescom": ("bescom.org", "bescom.co.in"),
    "tneb": ("tnebnet.org", "tangedco.org"),
    "mahadiscom": ("mahadiscom.in",),
}
BAIT = re.compile(
    r"kyc|verif|secure|refund|prize|claim|reward|loan|bijli|bill|customs|update|alert|support"
    r"|quick|track|job|lucky|win"
)
LINK = re.compile(
    r"(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,10}(?::\d+)?(?:/[^\s<>\"']*)?", re.IGNORECASE
)
_OFFICIAL_DOMAINS = {domain for domains in OFFICIAL.values() for domain in domains}


def _under(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def find_links(text: str) -> list[str]:
    """Links with a scheme, a path, or a domain that people actually use in messages."""
    common = re.compile(r"\.(com|in|org|net|co|xyz|top|online|info|site|live|app|me|ly|sbi)$")
    return [
        m.group().rstrip(".,)")
        for m in LINK.finditer(text)
        if "@" not in text[max(0, m.start() - 1) : m.start()]
        and ("://" in m.group() or "/" in m.group() or common.search(m.group().lower()))
    ]


def describe_link(link: str) -> dict[str, Any]:
    parsed = urlparse(link if "://" in link else f"https://{link}")
    host = (parsed.hostname or "").lower().removeprefix("www.")
    official = any(_under(host, d) for d in (*RESERVED, *_OFFICIAL_DOMAINS))
    words = re.split(r"[.-]", host)
    copied = next((b for b in OFFICIAL if b in words or (len(b) > 4 and b in host)), None)
    return {
        "host": host,
        "known_official_domain": official,
        "uses_name_of": copied if copied and not official else None,
        "shortened": host in SHORTENERS,
        "chat_invite": host in CHAT_INVITES,
        "installs_an_app": parsed.path.lower().endswith(".apk"),
        "uses_raw_ip": bool(re.fullmatch(r"[\d.]+", host)),
        "bait_words": sorted(set(BAIT.findall(host))) if not official else [],
    }


def is_suspicious(link: str) -> bool:
    facts = describe_link(link)
    return not facts["known_official_domain"] and bool(
        facts["uses_name_of"] or facts["shortened"] or facts["installs_an_app"]
        or facts["chat_invite"] or facts["uses_raw_ip"] or facts["bait_words"]
    )  # fmt: skip
