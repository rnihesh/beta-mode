"""Handles what people send to the bot: linking an account and the "I'm on it" button."""

import asyncio
import logging

import httpx

from .alerts import Alerts
from .channels import Telegram
from .families import Families

log = logging.getLogger(__name__)


class TelegramBot:
    def __init__(self, telegram: Telegram, families: Families, alerts: Alerts) -> None:
        self._telegram, self._families, self._alerts = telegram, families, alerts

    async def handle(self, update: dict) -> None:
        if query := update.get("callback_query"):
            await self._button(query)
        elif text := update.get("message", {}).get("text", ""):
            await self._message(str(update["message"]["chat"]["id"]), text)

    async def _message(self, chat_id: str, text: str) -> None:
        # Opening the bot by name sends a bare /start, so a pasted code works as well.
        code = text.removeprefix("/start").strip()
        if len(code.split()) != 1 or len(code) > 40:
            code = ""
        is_backup = code.startswith("backup-")
        family = self._families.by_link_code(code.removeprefix("backup-")) if code else None
        person = family and (family.backup if is_backup else family.guardian)
        if not person:
            reply = (
                "I don't know whose family this is yet. Send me the code shown next to "
                "Connect Telegram on your family page."
            )
        else:
            person.telegram_chat_id = chat_id
            self._families.save(family)
            names = " and ".join(p.name for p in family.parents)
            reply = f"Connected. I'll message you here if {names} may be talking to a scammer."
        await self._telegram.call("sendMessage", chat_id=chat_id, text=reply)

    async def _button(self, query: dict) -> None:
        action, _, rest = query.get("data", "").partition(":")
        family_id, _, alert_id = rest.partition(":")
        family = self._families.get(family_id) if action == "ack" else None
        chat = str(query["from"]["id"])
        people = [family.guardian, family.backup] if family else []
        if not any(p and p.telegram_chat_id == chat for p in people):
            await self._telegram.call(
                "answerCallbackQuery", callback_query_id=query["id"], text="This alert isn't yours."
            )
            return
        self._alerts.acknowledge(family_id, alert_id)
        await self._telegram.call(
            "answerCallbackQuery", callback_query_id=query["id"], text="Thanks. Call them now."
        )

    async def poll(self) -> None:
        """Local development only. On a server Telegram calls our webhook instead."""
        offset = 0
        while True:
            try:
                found = await self._telegram.call("getUpdates", wait=40, timeout=30, offset=offset)
                for update in found["result"]:
                    offset = update["update_id"] + 1
                    await self.handle(update)
                await asyncio.sleep(0 if found["result"] else 1)
            except (httpx.HTTPError, RuntimeError, ValueError) as error:
                log.warning("telegram polling failed: %s", type(error).__name__)
                await asyncio.sleep(5)
