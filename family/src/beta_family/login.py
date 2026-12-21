"""Email sign-in. The family page opens only after a 6-digit code sent to the child's email."""

import asyncio
import hashlib
import hmac
import logging
import secrets
import time
from collections.abc import Awaitable, Callable

from beta_contracts import Family, Lang

from .families import Families
from .store import Store

log = logging.getLogger(__name__)
CODE_MINUTES = 10
MAX_TRIES = 5
RESEND_SECONDS = 30
MAX_SENDS_PER_HOUR = 5
MAX_GUESSES_PER_HOUR = 20

type Sender = Callable[[str, str], Awaitable[None]]


def normal(email: str) -> str:
    return email.strip().lower()


def _key(email: str) -> str:
    return hashlib.sha256(normal(email).encode()).hexdigest()


def _digest(salt: str, code: str) -> str:
    return hmac.new(salt.encode(), code.encode(), hashlib.sha256).hexdigest()


def code_email(code: str, web_url: str) -> tuple[str, str]:
    """The sign-in email as plain text and as HTML. Inline styles only, so every mail app agrees."""
    text = (
        f"Your Beta Mode sign-in code is {code}.\n\n"
        f"It works for {CODE_MINUTES} minutes. If you didn't ask for it, you can ignore this email.\n\n"
        f"Beta Mode, {web_url}"
    )
    font = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="light"><title>Your Beta Mode code</title></head>
<body style="margin:0;padding:0;background:#f4f3ef">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f3ef">
<tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
  style="max-width:480px;background:#ffffff;border:1px solid #dcd9d2;border-radius:12px">
<tr><td style="padding:32px 32px 8px">
<img src="{web_url}/email-sign.png" width="220" height="52" alt="Beta Mode"
  style="display:block;border:0;width:220px;height:52px">
</td></tr>
<tr><td style="padding:16px 32px 0;font-family:{font};color:#1c1b19;font-size:17px;line-height:1.5">
Here is your code to sign in to your family page.
</td></tr>
<tr><td style="padding:20px 32px">
<div style="font-family:{font};font-size:36px;font-weight:700;letter-spacing:10px;color:#000000;
  background:#fff4cc;border-radius:8px;padding:16px 0;text-align:center">{code}</div>
</td></tr>
<tr><td style="padding:0 32px 32px;font-family:{font};color:#5e5a52;font-size:14px;line-height:1.5">
It works for {CODE_MINUTES} minutes. If you didn't ask for it, you can ignore this email.
Nobody from Beta Mode will ever ask you for this code.
</td></tr>
</table>
<p style="font-family:{font};color:#8a857b;font-size:12px;margin:16px 0 0">
Beta Mode, a family scam shield for Indian parents.
<a href="{web_url}" style="color:#8a857b">{web_url.removeprefix("https://")}</a></p>
</td></tr></table>
</body></html>"""
    return text, html


def ses_sender(sender: str, region: str, web_url: str, client=None) -> Sender:
    import boto3

    ses = client or boto3.client("sesv2", region_name=region)

    async def send(to: str, code: str) -> None:
        text, html = code_email(code, web_url)
        message = {
            "Subject": {"Data": f"{code} is your Beta Mode code"},
            "Body": {"Text": {"Data": text}, "Html": {"Data": html}},
        }
        await asyncio.to_thread(
            ses.send_email,
            FromEmailAddress=f"Beta Mode <{sender}>",
            Destination={"ToAddresses": [to]},
            Content={"Simple": message},
        )

    return send


async def log_sender(to: str, code: str) -> None:
    """Laptop only (LOGIN_CODES_IN_LOG=1): the code goes to the server log."""
    log.warning("sign-in code for %s: %s", to, code)


async def no_sender(to: str, code: str) -> None:
    raise RuntimeError("no email sender is set up")


class Login:
    def __init__(self, store: Store, families: Families, send: Sender) -> None:
        self._store, self._families, self.send = store, families, send

    async def start(self, email: str, signup: dict | None = None) -> None:
        """Sends a code. Says nothing about whether the email has a family."""
        email, now = normal(email), time.time()
        old = self._store.get("otp", "all", _key(email))
        if old and old["sent"] > now - RESEND_SECONDS:
            return
        known = self._families.by_email(email)
        if known is None and signup is None:
            return
        # Each code gets its own 5 tries. Wrong guesses across codes are capped per hour as well.
        recent = old if old and old["window"] > now - 3600 else None
        if recent and recent["sends"] >= MAX_SENDS_PER_HOUR:
            return
        code = f"{secrets.randbelow(10**6):06d}"
        salt = secrets.token_hex(8)
        doc = {
            "salt": salt,
            "digest": _digest(salt, code),
            "sent": now,
            "expires": now + CODE_MINUTES * 60,
            "window": recent["window"] if recent else now,
            "sends": recent["sends"] + 1 if recent else 1,
            "tries": 0,
            "guesses": recent["guesses"] if recent else 0,
            "signup": None if known else signup,
        }
        self._store.put("otp", "all", _key(email), doc, days=1)
        await self.send(email, code)

    def verify(self, email: str, code: str) -> tuple[str, Family] | None:
        email, key = normal(email), _key(normal(email))
        doc = self._store.get("otp", "all", key)
        if not doc or doc["expires"] < time.time() or doc["tries"] >= MAX_TRIES:
            return None
        if doc.get("guesses", 0) >= MAX_GUESSES_PER_HOUR:
            return None
        if not hmac.compare_digest(doc["digest"], _digest(doc["salt"], code.strip())):
            doc["tries"] += 1
            doc["guesses"] = doc.get("guesses", 0) + 1
            self._store.put("otp", "all", key, doc, days=1)
            return None
        self._store.delete("otp", "all", key)
        family = self._families.by_email(email)
        if family is None and doc["signup"]:
            s = doc["signup"]
            _, family = self._families.create(
                s["guardian_name"], s["parent_name"], s["parent_phone"], Lang(s["parent_lang"]),
                email=email,
            )  # fmt: skip
        if family is None:
            return None
        return self._families.issue_token(family), family
