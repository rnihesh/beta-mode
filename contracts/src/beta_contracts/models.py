from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

CONTRACT_VERSION = "1.0"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def now() -> datetime:
    return datetime.now(UTC)


class Model(BaseModel):
    # Every field is always sent, so the web types don't need to guess what may be missing.
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class Lang(StrEnum):
    HINDI = "hi"
    ENGLISH = "en"
    TELUGU = "te"
    TAMIL = "ta"
    KANNADA = "kn"
    MALAYALAM = "ml"
    MARATHI = "mr"
    GUJARATI = "gu"
    BENGALI = "bn"
    PUNJABI = "pa"
    ODIA = "or"


class RiskLevel(StrEnum):
    SAFE = "safe"
    WATCH = "watch"
    DANGER = "danger"


class ScamKind(StrEnum):
    DIGITAL_ARREST = "digital_arrest"
    KYC_BLOCK = "kyc_block"
    UTILITY_CUT = "utility_cut"
    PARCEL = "parcel"
    CREDENTIALS = "credentials"
    REMOTE_ACCESS = "remote_access"
    SIM_BLOCK = "sim_block"
    FAMILY_EMERGENCY = "family_emergency"
    PRIZE_OR_JOB = "prize_or_job"
    OTHER = "other"


class CueKind(StrEnum):
    """One thing the caller did. Several cues together make a scam script."""

    AUTHORITY = "authority"
    ACCUSATION = "accusation"
    ARREST_THREAT = "arrest_threat"
    ISOLATION = "isolation"
    CREDENTIALS = "credentials"
    REMOTE_ACCESS = "remote_access"
    MONEY = "money"
    URGENCY = "urgency"
    ACCOUNT_BLOCK = "account_block"
    SIM_BLOCK = "sim_block"
    UTILITY_CUT = "utility_cut"
    PARCEL = "parcel"
    PRIZE_OR_JOB = "prize_or_job"
    FAMILY_EMERGENCY = "family_emergency"
    ODD_CONTACT = "odd_contact"
    OPEN_LINK = "open_link"
    SCAM_WORDING = "scam_wording"


class TranscriptSegment(Model):
    seq: int = Field(ge=0)
    text: str
    lang: Lang | None = None
    is_final: bool = True
    speaker: Literal["caller", "parent"] | None = Field(
        default=None, description="Worked out from what is said, shortly after the line arrives"
    )
    start_ms: int = 0
    end_ms: int = 0


class RedFlag(Model):
    cue: CueKind
    quote: str = Field(description="Exact words from the transcript or message")
    segment_seq: int | None = None


class Advisory(Model):
    id: str
    issuer: str
    title: str
    url: str
    published: str
    quote: str = Field(description="Verbatim sentence from the official source")
    advice_en: str
    advice_hi: str
    kinds: list[ScamKind]


class Verdict(Model):
    risk: int = Field(ge=0, le=100)
    level: RiskLevel
    kind: ScamKind | None = None
    flags: list[RedFlag] = []
    advisory: Advisory | None = None
    reason: str = ""
    engine: Literal["rules", "reader", "agent", "rules+agent"] = "rules"
    latency_ms: int = 0


class Warning(Model):
    """What the parent sees and hears. Comes from fixed templates, never free model text."""

    kind: ScamKind
    lang: Lang
    text: str = Field(description="Shown and spoken, in the parent's language")
    text_en: str
    audio: str = Field(default="", description="Path of a recorded voice, or empty")


class DeliveryState(StrEnum):
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"


class Delivery(Model):
    channel: Literal["telegram", "email", "dashboard"]
    state: DeliveryState
    detail: str = ""
    at: datetime = Field(default_factory=now)


class AlertState(StrEnum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    ESCALATED = "escalated"


class Alert(Model):
    id: str = Field(default_factory=lambda: new_id("alt"))
    family_id: str
    parent_id: str
    parent_name: str
    parent_phone: str = ""
    source: Literal["call", "message"]
    source_id: str
    verdict: Verdict
    created_at: datetime = Field(default_factory=now)
    state: AlertState = AlertState.OPEN
    deliveries: list[Delivery] = []


class Parent(Model):
    id: str = Field(default_factory=lambda: new_id("par"))
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(default="", max_length=20)
    lang: Lang = Lang.HINDI
    guard_token: str
    drill_consent: bool = False


class Guardian(Model):
    name: str = Field(min_length=1, max_length=60)
    email: str = ""
    telegram_chat_id: str = ""


class Family(Model):
    id: str = Field(default_factory=lambda: new_id("fam"))
    guardian: Guardian
    backup: Guardian | None = None
    parents: list[Parent] = []
    link_code: str
    backup_code: str = ""
    created_at: datetime = Field(default_factory=now)


class CallRecord(Model):
    id: str = Field(default_factory=lambda: new_id("call"))
    parent_id: str
    started_at: datetime = Field(default_factory=now)
    ended_at: datetime | None = None
    transcript: list[TranscriptSegment] = []
    verdict: Verdict | None = None
    warned: bool = False
    sample: bool = False


class MessageCheck(Model):
    id: str = Field(default_factory=lambda: new_id("chk"))
    parent_id: str
    text: str
    via: Literal["text", "screenshot", "recording"] = "text"
    verdict: Verdict
    created_at: datetime = Field(default_factory=now)


class DrillStep(Model):
    """One caller line and what the parent did after it."""

    caller: str
    parent: str = ""
    slip: CueKind | None = None


class DrillReport(Model):
    id: str = Field(default_factory=lambda: new_id("drl"))
    parent_id: str
    script_id: str
    title: str
    started_at: datetime = Field(default_factory=now)
    ended_at: datetime | None = None
    steps: list[DrillStep] = []
    outcome: Literal["running", "hung_up", "slipped", "held_out", "cancelled"] = "running"
    caught: list[CueKind] = []
    missed: list[CueKind] = []
    tip: str = Field(default="", description="In the parent's language")
    tip_en: str = ""


class DrillInvite(Model):
    """The child asked for a practice call. The parent starts it when they like."""

    id: str = Field(default_factory=lambda: new_id("inv"))
    parent_id: str
    script_id: str
    title: str
    created_at: datetime = Field(default_factory=now)


class Complaint(Model):
    """A report the family filed on a government portal, kept so they can follow it up."""

    id: str = Field(default_factory=lambda: new_id("cmp"))
    item_id: str
    portal: Literal["chakshu", "ncrp", "1909"]
    reference: str = Field(default="", max_length=60)
    filed_at: datetime = Field(default_factory=now)


# --- Live call socket: server to browser ---------------------------------------------------


class ReadyEvent(Model):
    type: Literal["ready"] = "ready"
    version: str = CONTRACT_VERSION
    call_id: str
    engine: str


class TranscriptEvent(Model):
    type: Literal["transcript"] = "transcript"
    segment: TranscriptSegment


class VerdictEvent(Model):
    type: Literal["verdict"] = "verdict"
    verdict: Verdict


class WarningEvent(Model):
    type: Literal["warning"] = "warning"
    warning: Warning
    verdict: Verdict


class AlertEvent(Model):
    type: Literal["alert"] = "alert"
    alert_id: str
    guardian_name: str
    delivered: bool


class ErrorEvent(Model):
    type: Literal["error"] = "error"
    message: str


class EndedEvent(Model):
    type: Literal["ended"] = "ended"
    call_id: str


ServerEvent = Annotated[
    ReadyEvent
    | TranscriptEvent
    | VerdictEvent
    | WarningEvent
    | AlertEvent
    | ErrorEvent
    | EndedEvent,
    Field(discriminator="type"),
]
server_event_adapter: TypeAdapter[ServerEvent] = TypeAdapter(ServerEvent)


# --- Live call socket: browser to server. Audio goes as binary frames: 16 kHz mono PCM16 LE. --


class StartCommand(Model):
    type: Literal["start"] = "start"
    sample: str | None = Field(default=None, description="Play a built-in sample call instead")


class StopCommand(Model):
    type: Literal["stop"] = "stop"


ClientCommand = Annotated[StartCommand | StopCommand, Field(discriminator="type")]
client_command_adapter: TypeAdapter[ClientCommand] = TypeAdapter(ClientCommand)


class Timeline(Model):
    """Everything the child's page needs in one response."""

    family: Family
    alerts: list[Alert] = []
    calls: list[CallRecord] = []
    checks: list[MessageCheck] = []
    drills: list[DrillReport] = []
    invites: list[DrillInvite] = []
    complaints: list[Complaint] = []


class Contract(Model):
    """Root used only to export one schema that reaches every type."""

    server_event: ServerEvent
    client_command: ClientCommand
    timeline: Timeline


__all__ = [
    "CONTRACT_VERSION", "Advisory", "Alert", "AlertEvent", "AlertState", "CallRecord",
    "ClientCommand", "Complaint", "Contract", "CueKind", "Delivery", "DeliveryState", "DrillInvite", "DrillReport",
    "DrillStep", "EndedEvent", "ErrorEvent", "Family", "Guardian", "Lang", "MessageCheck",
    "Model", "Parent", "ReadyEvent", "RedFlag", "RiskLevel", "ScamKind", "ServerEvent",
    "StartCommand", "StopCommand", "Timeline", "TranscriptEvent", "TranscriptSegment", "Verdict",
    "VerdictEvent", "Warning", "WarningEvent", "client_command_adapter", "new_id", "now",
    "server_event_adapter",
]  # fmt: skip
