"""Prepares a complaint for the official portals. A person always files it themselves.

Chakshu asks the person to prove their own mobile number with an OTP, solve a CAPTCHA and sign a
declaration, and no public API was found, so Beta Mode fills in everything except those.
"""

import re
from datetime import datetime
from typing import Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo

from beta_brain.links import find_links
from beta_contracts import CallRecord, CueKind, MessageCheck, Model, ScamKind

INDIA = ZoneInfo("Asia/Kolkata")
CHAKSHU = "https://sancharsaathi.gov.in/sfc/Home/sfc-complaint.jsp"
NCRP = "https://cybercrime.gov.in"
CHAKSHU_DAYS = 30

# Option names exactly as they appear on the Chakshu form.
_BANK = "KYC and Payment related to Bank / Electricity / Gas / Insurance etc"
_POLICE = "Impersonation as Police, CBI, Customs, Aadhaar, RBI etc"
_OTHER = "Any Other Suspected Fraud"
CATEGORY = {
    ScamKind.DIGITAL_ARREST: _POLICE,
    ScamKind.PARCEL: _POLICE,
    ScamKind.KYC_BLOCK: _BANK,
    ScamKind.UTILITY_CUT: _BANK,
    ScamKind.CREDENTIALS: _BANK,
    ScamKind.REMOTE_ACCESS: _OTHER,
    ScamKind.SIM_BLOCK: "Impersonation as DoT / TRAI",
    ScamKind.FAMILY_EMERGENCY: "Impersonation as a relative / friend",
    ScamKind.PRIZE_OR_JOB: "Online job / lottery /gifts/loan offers",
    ScamKind.OTHER: _OTHER,
}
DID = {
    CueKind.AUTHORITY: "claimed to be a government or police officer",
    CueKind.ACCUSATION: "said there was a case or illegal activity in our name",
    CueKind.ARREST_THREAT: "threatened arrest",
    CueKind.ISOLATION: "told us not to tell anyone or not to end the call",
    CueKind.CREDENTIALS: "asked for an OTP, PIN or bank details",
    CueKind.REMOTE_ACCESS: "asked us to install an app or share the screen",
    CueKind.MONEY: "asked for money",
    CueKind.URGENCY: "pressed us to act at once",
    CueKind.ACCOUNT_BLOCK: "said the bank account or KYC would be blocked",
    CueKind.SIM_BLOCK: "said the phone number would be disconnected",
    CueKind.UTILITY_CUT: "threatened to cut the electricity or gas",
    CueKind.PARCEL: "said there was a problem with a parcel in our name",
    CueKind.PRIZE_OR_JOB: "offered a prize, loan or easy income",
    CueKind.FAMILY_EMERGENCY: "said a relative was in trouble",
    CueKind.ODD_CONTACT: "sent an unofficial link or number",
    CueKind.OPEN_LINK: "told us to use a link, QR code or number they gave",
    CueKind.SCAM_WORDING: "wrote in the style of known scam messages",
}
_PHONE = re.compile(r"(?<!\d)(?:\+?91[- ]?)?([6-9]\d{4})[- ]?(\d{5})(?!\d)")
_NOT_ALLOWED = re.compile(r"""[^A-Za-z0-9 \-*#,.!?:/%"{}+()&@]+""")


class Draft(Model):
    medium: Literal["Call", "SMS", "WhatsApp"]
    category: str
    sender: str
    happened_on: str
    happened_at: str
    details: str
    phone_numbers: list[str]
    links: list[str]
    needs_screenshot: bool
    too_old: bool
    chakshu_url: str = CHAKSHU
    ncrp_url: str = NCRP
    sms_1909: str = ""


def clean(text: str) -> str:
    """Keep only the characters the Chakshu form accepts."""
    return re.sub(r" +", " ", _NOT_ALLOWED.sub(" ", text.replace("’", "").replace("'", ""))).strip()


def prepare(
    item: CallRecord | MessageCheck, sender: str, medium: Literal["Call", "SMS", "WhatsApp"]
) -> Draft:
    verdict = item.verdict
    at = item.started_at if isinstance(item, CallRecord) else item.created_at
    local = at.astimezone(INDIA)
    body = "\n".join(s.text for s in item.transcript) if isinstance(item, CallRecord) else item.text
    numbers = ["".join(m.groups()) for m in _PHONE.finditer(body)]
    links = find_links(body)
    acts = [DID[f.cue] for f in verdict.flags] if verdict else []
    who = "The caller" if medium == "Call" else "The sender"
    story = f"{who} {_join(acts)}." if acts else f"{who} was suspicious."
    quotes = [q for f in (verdict.flags if verdict else []) if len(q := clean(f.quote)) > 15]
    if quotes:
        story += " Exact words: " + " ".join(f'"{q}"' for q in dict.fromkeys(quotes[:3]))
    digits = re.sub(r"\D", "", sender)
    return Draft(
        medium=medium,
        category=CATEGORY[(verdict and verdict.kind) or ScamKind.OTHER],
        sender=sender.strip(),
        happened_on=f"{local:%d/%m/%Y}",
        happened_at=f"{local:%I:%M %p}",
        details=clean(story)[:900],
        phone_numbers=list(dict.fromkeys(numbers)),
        links=list(dict.fromkeys(links)),
        needs_screenshot=medium != "Call",
        too_old=(datetime.now(INDIA) - local).days >= CHAKSHU_DAYS,
        sms_1909=_sms(body, sender.strip(), local, medium) if digits or sender.strip() else "",
    )


def _join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def _sms(body: str, sender: str, at: datetime, medium: str) -> str:
    """TRAI's format for spam by call or SMS: what was said, the number, dd/mm/yy."""
    if medium == "WhatsApp":
        return ""
    gist = clean(body)[:80].replace(",", " ") or "Fraud call"
    return f"sms:1909?&body={quote(f'{gist}, {sender}, {at:%d/%m/%y}')}"
