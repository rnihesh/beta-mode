"""Tell the child at once. If nobody answers, tell the backup person."""

import asyncio
import json
import logging
from typing import Literal, Protocol

from beta_contracts import (
    Alert,
    AlertState,
    Delivery,
    DeliveryState,
    Family,
    Guardian,
    Parent,
    Verdict,
)

from .families import Families

log = logging.getLogger(__name__)


class Channel(Protocol):
    name: str

    async def send(self, guardian: Guardian, alert: Alert) -> Delivery: ...


class AlertSteps:
    """The steps themselves. Run in-process locally, or one Lambda call each on AWS."""

    def __init__(self, families: Families, channels: list[Channel]) -> None:
        self._families = families
        self._channels = channels

    async def _tell(self, guardian: Guardian, alert: Alert) -> list[Delivery]:
        return list(await asyncio.gather(*(c.send(guardian, alert) for c in self._channels)))

    def _load(self, family_id: str, alert_id: str) -> tuple[Family | None, Alert | None]:
        return self._families.get(family_id), self._families.find(Alert, family_id, alert_id)

    async def notify(self, family_id: str, alert_id: str) -> Alert | None:
        family, alert = self._load(family_id, alert_id)
        if family is None or alert is None:
            return None
        sent = await self._tell(family.guardian, alert)
        # The child may have answered while messages were going out, so read it again.
        alert = self._families.find(Alert, family_id, alert_id) or alert
        alert.deliveries += sent
        self._families.record(family_id, alert)
        return alert

    async def escalate(self, family_id: str, alert_id: str) -> Alert | None:
        family, alert = self._load(family_id, alert_id)
        if family is None or alert is None or alert.state is not AlertState.OPEN:
            return alert
        if family.backup is None:
            return alert
        alert.state = AlertState.ESCALATED
        self._families.record(family_id, alert)
        alert.deliveries += await self._tell(family.backup, alert)
        self._families.record(family_id, alert)
        return alert


class Workflow(Protocol):
    async def run(self, alert: Alert) -> None: ...


class LocalWorkflow:
    def __init__(self, steps: AlertSteps, escalate_after: int) -> None:
        self._steps = steps
        self._wait = escalate_after
        self._waiting: set[asyncio.Task] = set()

    async def run(self, alert: Alert) -> None:
        await self._steps.notify(alert.family_id, alert.id)

        async def later() -> None:
            await asyncio.sleep(self._wait)
            await self._steps.escalate(alert.family_id, alert.id)

        task = asyncio.create_task(later())
        self._waiting.add(task)
        task.add_done_callback(self._waiting.discard)


class StepFunctionsWorkflow:
    def __init__(self, arn: str, region: str, escalate_after: int, client=None) -> None:
        import boto3

        self._arn, self._wait = arn, escalate_after
        self._client = client or boto3.client("stepfunctions", region_name=region)

    async def run(self, alert: Alert) -> None:
        body = {"family_id": alert.family_id, "alert_id": alert.id, "wait": self._wait}
        await asyncio.to_thread(
            self._client.start_execution,
            stateMachineArn=self._arn,
            name=alert.id,  # the same alert can't start twice
            input=json.dumps(body),
        )


class Alerts:
    def __init__(self, families: Families, workflow: Workflow) -> None:
        self._families = families
        self._workflow = workflow

    async def raise_alert(
        self,
        family: Family,
        parent: Parent,
        verdict: Verdict,
        source: Literal["call", "message"],
        source_id: str,
    ) -> Alert:
        alert = Alert(
            family_id=family.id,
            parent_id=parent.id,
            parent_name=parent.name,
            parent_phone=parent.phone,
            source=source,
            source_id=source_id,
            verdict=verdict,
            deliveries=[Delivery(channel="dashboard", state=DeliveryState.SENT)],
        )
        self._families.record(family.id, alert)
        try:
            await self._workflow.run(alert)
        except Exception:
            log.exception("alert workflow failed for %s", alert.id)
        return self._families.find(Alert, family.id, alert.id) or alert

    def acknowledge(self, family_id: str, alert_id: str) -> Alert | None:
        alert = self._families.find(Alert, family_id, alert_id)
        if alert:
            alert.state = AlertState.ACKNOWLEDGED
            self._families.record(family_id, alert)
        return alert


def reached(alert: Alert) -> bool:
    """Was the child told somewhere other than the web page?"""
    return any(d.state is DeliveryState.SENT and d.channel != "dashboard" for d in alert.deliveries)
