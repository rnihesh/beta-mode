"""Entry point for the two Step Functions tasks. Same code as the local workflow."""

import asyncio

import httpx

from .alerts import AlertSteps
from .channels import make_channels
from .config import Settings
from .families import Families
from .store import make_store


async def _run(event: dict) -> dict:
    settings = Settings()
    async with httpx.AsyncClient() as http:
        steps = AlertSteps(
            Families(make_store(settings), settings.keep_days), make_channels(settings, http)
        )
        step = {"notify": steps.notify, "escalate": steps.escalate}[event["step"]]
        alert = await step(event["family_id"], event["alert_id"])
    if alert is None:
        return {"state": "deleted", "failed": False}
    tried = [
        d for d in alert.deliveries if d.state in ("sent", "failed") and d.channel != "dashboard"
    ]
    return {
        "state": alert.state.value,
        "failed": bool(tried) and all(d.state == "failed" for d in tried),
    }


def handler(event: dict, _context) -> dict:
    return asyncio.run(_run(event))
