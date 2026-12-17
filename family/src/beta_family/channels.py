"""Ways to reach the child. Each returns a Delivery and never raises."""

import asyncio
import html
import logging

import httpx
from beta_contracts import Alert, Delivery, DeliveryState, Guardian

log = logging.getLogger(__name__)

WHAT = {
    "digital_arrest": "a fake police or CBI officer",
    "kyc_block": "someone threatening to block a bank account",
    "utility_cut": "someone threatening to cut the electricity",
    "parcel": "a fake parcel or customs officer",
    "credentials": "someone asking for an OTP or PIN",
    "remote_access": "someone asking to install a screen-sharing app",
    "sim_block": "someone threatening to block the phone number",
    "family_emergency": "someone claiming a relative is in trouble",
    "prize_or_job": "a fake prize, loan or job",
    "other": "a suspicious contact",
}


def headline(alert: Alert) -> str:
    where = "on a call with" if alert.source == "call" else "got a message from"
    return f"{alert.parent_name} {where} {WHAT[alert.verdict.kind or 'other']}"


def body_lines(alert: Alert) -> list[str]:
    lines = [f"“{q}”" for q in dict.fromkeys(f.quote for f in alert.verdict.flags)][:4]
    if advisory := alert.verdict.advisory:
        lines.append(f"{advisory.issuer}: {advisory.advice_en}")
    return lines


class Telegram:
    name = "telegram"

    def __init__(self, token: str, http: httpx.AsyncClient) -> None:
        self._url = f"https://api.telegram.org/bot{token}/"
        self._http = http

    async def call(self, method: str, wait: float = 5, **body) -> dict:
        reply = await self._http.post(self._url + method, json=body, timeout=wait)
        data = reply.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("description", "Telegram refused the message"))
        return data

    async def _send_surely(self, message: dict) -> None:
        """Try again after a network blip. Getting an alert twice beats never getting it."""
        for wait in (0.5, 1.5, None):
            try:
                await self.call("sendMessage", **message)
                return
            except httpx.TransportError:
                if wait is None:
                    raise
                await asyncio.sleep(wait)

    async def send(self, guardian: Guardian, alert: Alert) -> Delivery:
        if not guardian.telegram_chat_id:
            return Delivery(
                channel="telegram", state=DeliveryState.SKIPPED, detail="Telegram isn't linked"
            )
        parts = [f"<b>{html.escape(headline(alert))}</b>", ""]
        parts += [html.escape(line) for line in body_lines(alert)]
        if alert.verdict.advisory:
            parts.append(html.escape(alert.verdict.advisory.url))
        if alert.parent_phone:  # Telegram turns a phone number into a tap-to-call link
            parts += [
                "",
                f"Call {html.escape(alert.parent_name)}: {html.escape(alert.parent_phone)}",
            ]
        button = {"text": "I'm on it", "callback_data": f"ack:{alert.family_id}:{alert.id}"}
        message = {
            "chat_id": guardian.telegram_chat_id,
            "text": "\n".join(parts),
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
            "reply_markup": {"inline_keyboard": [[button]]},
        }
        try:
            await self._send_surely(message)
        except (httpx.HTTPError, RuntimeError, ValueError) as error:
            # Never log the request itself: its URL contains the bot token.
            log.warning("telegram delivery failed: %s", type(error).__name__)
            return Delivery(
                channel="telegram", state=DeliveryState.FAILED, detail="Telegram failed"
            )
        return Delivery(channel="telegram", state=DeliveryState.SENT)


class Email:
    name = "email"

    def __init__(self, sender: str, region: str, web_url: str, client=None) -> None:
        import boto3

        self._sender, self._web = sender, web_url
        self._ses = client or boto3.client("sesv2", region_name=region)

    async def send(self, guardian: Guardian, alert: Alert) -> Delivery:
        if not guardian.email:
            return Delivery(channel="email", state=DeliveryState.SKIPPED, detail="No email address")
        lines = [headline(alert), "", *body_lines(alert)]
        if alert.verdict.advisory:
            lines.append(alert.verdict.advisory.url)
        if alert.parent_phone:
            lines += ["", f"Call {alert.parent_name}: {alert.parent_phone}"]
        message = {
            "Subject": {"Data": headline(alert)},
            "Body": {"Text": {"Data": "\n".join(lines)}},
        }
        try:
            await asyncio.to_thread(
                self._ses.send_email,
                FromEmailAddress=self._sender,
                Destination={"ToAddresses": [guardian.email]},
                Content={"Simple": message},
            )
        except Exception as error:
            log.warning("email delivery failed: %s", type(error).__name__)
            return Delivery(channel="email", state=DeliveryState.FAILED, detail="Email failed")
        return Delivery(channel="email", state=DeliveryState.SENT)


def make_channels(settings, http: httpx.AsyncClient) -> list[Telegram | Email]:
    channels: list[Telegram | Email] = []
    if settings.telegram_token:
        channels.append(Telegram(settings.telegram_token, http))
    if settings.email_from:
        channels.append(Email(settings.email_from, settings.region, settings.web_url))
    return channels
