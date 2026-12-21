"""HTTP and socket API. Run with: uv run uvicorn beta_family.app:app"""

import asyncio
import contextlib
import json
import logging
import re
import secrets
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Annotated, Literal

import httpx
from beta_brain import (
    FORMATS,
    DrillSession,
    check_message,
    get_script,
    list_scripts,
    make_judge,
    make_reader,
    make_screen_reader,
    voice_folder,
    warning_for,
)
from beta_contracts import (
    Alert,
    CallRecord,
    Complaint,
    DrillInvite,
    ErrorEvent,
    Lang,
    MessageCheck,
    Model,
    RiskLevel,
    StartCommand,
    StopCommand,
    client_command_adapter,
)
from beta_ears import (
    UnreadableMedia,
    call_languages,
    decode_to_pcm,
    get_sample,
    list_samples,
    make_transcriber,
    pace,
)
from fastapi import (
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse
from pydantic import Field, ValidationError

from .alerts import Alerts, AlertSteps, LocalWorkflow, StepFunctionsWorkflow, reached
from .budget import BudgetedJudge, DailyBudget, RateLimit
from .channels import Telegram, make_channels
from .config import Settings
from .families import Access, Families
from .live import LiveCall
from .login import Login, log_sender, no_sender, ses_sender
from .report import Draft, prepare
from .store import make_store
from .telegram_bot import TelegramBot

log = logging.getLogger(__name__)
# httpx logs full addresses, and Telegram puts the bot token in them.
logging.getLogger("httpx").setLevel(logging.WARNING)
MAX_FILE = 8 * 1024 * 1024
MAX_DRILLS = 500
PAID_EARS = ("sarvam", "transcribe")
BENCHMARK = Path(__file__).resolve().parents[3] / "brain" / "eval" / "results.json"


EmailText = Annotated[str, Field(max_length=200, pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Email = Annotated[str, Field(min_length=3, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class NewFamily(Model):
    email: Email
    guardian_name: str = Field(min_length=1, max_length=60)
    parent_name: str = Field(min_length=1, max_length=60)
    parent_phone: str = Field(default="", max_length=20, pattern=r"^[+\d\s-]*$")
    parent_lang: Lang = Lang.HINDI


class NewParent(Model):
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(default="", max_length=20, pattern=r"^[+\d\s-]*$")
    lang: Lang = Lang.HINDI


class Contacts(Model):
    backup_name: str = Field(default="", max_length=60)


class SignIn(Model):
    email: Email


class Code(Model):
    email: Email
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class NewCheck(Model):
    text: str = Field(min_length=1, max_length=4000)
    parent_id: str | None = None


class Consent(Model):
    agreed: bool


class Language(Model):
    lang: Lang


class StartDrill(Model):
    script_id: str
    parent_id: str | None = None


class DrillReply(Model):
    text: str = Field(default="", max_length=500)
    action: Literal["reply", "hang_up"] = "reply"


class Services:
    """Everything the routes share, built once per process."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self.settings = settings
        store = make_store(settings)
        self.families = Families(store, settings.keep_days)
        self.channels = make_channels(settings, http)
        steps = AlertSteps(self.families, self.channels)
        workflow = (
            StepFunctionsWorkflow(
                settings.state_machine_arn, settings.region, settings.escalate_after
            )
            if settings.workflow == "stepfunctions"
            else LocalWorkflow(steps, settings.escalate_after)
        )
        self.alerts = Alerts(self.families, workflow)
        self.budget = DailyBudget(settings.max_agent_calls_per_day)
        self.speech = DailyBudget(settings.max_speech_minutes_per_day * 60)
        judge = make_judge(
            settings.brain_engine,
            region=settings.region,
            bedrock_model=settings.model_id,
            keys={"openai": settings.openai_key, "anthropic": settings.anthropic_key},
        )
        self.judge = BudgetedJudge(judge, self.budget) if judge else None
        self.cues = make_reader(
            settings.fast_reader, {"prism": settings.sarvam_key, "jev": settings.typesafe_key}
        )
        self.screens = make_screen_reader()
        telegram = next((c for c in self.channels if isinstance(c, Telegram)), None)
        self.bot = TelegramBot(telegram, self.families, self.alerts) if telegram else None
        self.drills: dict[str, tuple[str, DrillSession]] = {}
        self.live_calls = 0
        self.new_family_limit = RateLimit(10, 3600)
        self.check_limit = RateLimit(30, 600)
        self.call_limit = RateLimit(20, 600)
        self.code_limit = RateLimit(10, 600)
        if settings.email_from:
            send = ses_sender(settings.email_from, settings.region, settings.web_url)
        else:
            send = log_sender if settings.login_codes_in_log else no_sender
        self.login = Login(store, self.families, send)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with httpx.AsyncClient() as http:
        app.state.services = Services(Settings(), http)
        bot, polling = app.state.services.bot, None
        if bot and app.state.services.settings.telegram_poll:
            polling = asyncio.create_task(bot.poll())
        yield
        if polling:
            polling.cancel()


app = FastAPI(
    title="Beta Mode", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json"
)


def services(request: Request) -> Services:
    return request.app.state.services


S = Annotated[Services, Depends(services)]


def access(s: S, authorization: Annotated[str, Header()] = "") -> Access:
    found = s.families.by_token(authorization.removeprefix("Bearer ").strip())
    if found is None:
        raise HTTPException(401, "This link doesn't work any more. Ask for a new one.")
    return found


def guardian(found: Annotated[Access, Depends(access)]) -> Access:
    if found.parent is not None:
        raise HTTPException(403, "Only the family page can do this.")
    return found


def parent_side(found: Annotated[Access, Depends(access)]) -> Access:
    if found.parent is None:
        raise HTTPException(403, "Open the parent's link to do this.")
    return found


Anyone = Annotated[Access, Depends(access)]
Child = Annotated[Access, Depends(guardian)]
ParentSide = Annotated[Access, Depends(parent_side)]


def caller_ip(request: Request | WebSocket) -> str:
    return request.client.host if request.client else "unknown"


def pick_parent(found: Access, parent_id: str | None):
    if found.parent:
        return found.parent
    for parent in found.family.parents:
        if parent_id in (None, parent.id):
            return parent
    raise HTTPException(404, "That parent isn't in this family.")


# --- family page ---------------------------------------------------------------------------


@app.get("/api/health")
def health(s: S) -> dict:
    return {
        "ok": True,
        "ears": s.settings.ears_engine,
        "brain": s.settings.brain_engine,
        "store": s.settings.store,
        "workflow": s.settings.workflow,
        "telegram": s.bot is not None,
        "email": any(c.name == "email" for c in s.channels),
    }


SENT = {"sent": True}


@app.post("/api/families", status_code=202)
async def create_family(body: NewFamily, request: Request, s: S) -> dict:
    """Nothing is made until the code from the email comes back."""
    if not s.new_family_limit.allow(caller_ip(request)):
        raise HTTPException(429, "Too many new families from here. Try again in an hour.")
    signup = body.model_dump(exclude={"email"}, mode="json")
    await _send_code(s, request, body.email, signup)
    return SENT


@app.post("/api/demo", status_code=201)
def create_demo(request: Request, s: S) -> dict:
    """The /try page: a throwaway family with no email, so nobody can sign in to it later."""
    if not s.new_family_limit.allow(caller_ip(request)):
        raise HTTPException(429, "Too many demos from here. Try again in an hour.")
    token, family = s.families.create("Asha", "Papa", "", Lang.HINDI)
    return {"token": token, "family": family}


@app.post("/api/login", status_code=202)
async def sign_in(body: SignIn, request: Request, s: S) -> dict:
    await _send_code(s, request, body.email)
    return SENT


async def _send_code(s: Services, request: Request, email: str, signup: dict | None = None):
    if not s.code_limit.allow(caller_ip(request)):
        raise HTTPException(429, "Too many codes asked for. Wait ten minutes and try again.")
    try:
        await s.login.start(email, signup)
    except Exception as error:
        # Same reply either way, so the answer never shows whether an email has a family.
        log.warning("sign-in email failed: %s", type(error).__name__)


@app.post("/api/login/verify")
def verify_code(body: Code, request: Request, s: S) -> dict:
    if not s.code_limit.allow(caller_ip(request)):
        raise HTTPException(429, "Too many tries. Wait ten minutes and try again.")
    found = s.login.verify(body.email, body.code)
    if found is None:
        raise HTTPException(401, "That code is wrong or has expired. Ask for a new one.")
    token, family = found
    return {"token": token, "family": family}


@app.get("/api/family")
def read_family(found: Child, s: S) -> dict:
    def telegram_link(code: str) -> str | None:
        name = s.settings.telegram_bot
        return f"https://t.me/{name}?start={code}" if s.bot and name and code else None

    return {
        "timeline": s.families.timeline(found.family),
        "telegram_link": telegram_link(found.family.link_code),
        "backup_telegram_link": telegram_link(found.family.backup_code),
        "email_ready": any(c.name == "email" for c in s.channels),
    }


@app.post("/api/family/parents", status_code=201)
def add_parent(body: NewParent, found: Child, s: S) -> dict:
    if len(found.family.parents) >= 6:
        raise HTTPException(409, "A family can have up to six parents.")
    return {"family": s.families.add_parent(found.family, body.name, body.phone, body.lang)}


@app.put("/api/family/contacts")
def save_contacts(body: Contacts, found: Child, s: S) -> dict:
    family = found.family
    s.families.set_backup(family, body.backup_name, "")
    return {"family": family}


@app.delete("/api/family", status_code=204)
def delete_family(found: Child, s: S, authorization: Annotated[str, Header()] = "") -> None:
    s.families.forget_family(found.family, authorization.removeprefix("Bearer ").strip())


@app.delete("/api/family/items/{item_id}", status_code=204)
def delete_item(item_id: str, found: Child, s: S) -> None:
    s.families.forget(found.family.id, item_id)


@app.post("/api/alerts/{alert_id}/ack")
def acknowledge(alert_id: str, found: Child, s: S) -> Alert:
    alert = s.alerts.acknowledge(found.family.id, alert_id)
    if alert is None:
        raise HTTPException(404, "That alert was deleted.")
    return alert


class ReportAsk(Model):
    sender: str = Field(default="", max_length=40)
    medium: Literal["Call", "SMS", "WhatsApp"]


class Filed(Model):
    portal: Literal["chakshu", "ncrp", "1909"]
    reference: str = Field(default="", max_length=60)


def _find_item(s: Services, family_id: str, item_id: str) -> CallRecord | MessageCheck:
    item = s.families.find(CallRecord, family_id, item_id) or s.families.find(
        MessageCheck, family_id, item_id
    )
    if item is None:
        raise HTTPException(404, "That call or message was deleted.")
    return item


@app.post("/api/family/items/{item_id}/report")
def prepare_report(item_id: str, body: ReportAsk, found: Child, s: S) -> Draft:
    return prepare(_find_item(s, found.family.id, item_id), body.sender, body.medium)


@app.post("/api/family/items/{item_id}/filed", status_code=201)
def save_filed(item_id: str, body: Filed, found: Child, s: S) -> Complaint:
    _find_item(s, found.family.id, item_id)
    complaint = Complaint(item_id=item_id, portal=body.portal, reference=body.reference.strip())
    s.families.record(found.family.id, complaint)
    return complaint


@app.post("/api/family/invites", status_code=201)
def invite_to_drill(body: StartDrill, found: Child, s: S) -> DrillInvite:
    parent, script = pick_parent(found, body.parent_id), get_script(body.script_id)
    if script is None:
        raise HTTPException(404, "That practice call doesn't exist.")
    if not parent.drill_consent:
        raise HTTPException(409, f"{parent.name} hasn't agreed to practice calls yet.")
    invite = DrillInvite(parent_id=parent.id, script_id=script.id, title=script.title)
    s.families.record(found.family.id, invite)
    return invite


# --- parent page ---------------------------------------------------------------------------


@app.get("/api/guard")
def read_guard(found: ParentSide, s: S) -> dict:
    invites = [
        i for i in s.families.timeline(found.family).invites if i.parent_id == found.parent.id
    ]
    return {
        "parent": found.parent.model_dump(exclude={"guard_token"}),
        "guardian_name": found.family.guardian.name,
        "live_ready": s.settings.ears_engine != "scripted",
        "screenshots_ready": s.screens is not None,
        "samples": [{"id": x.id, "title": x.title, "is_scam": x.is_scam} for x in list_samples()],
        "invites": invites,
    }


@app.put("/api/guard/language")
def set_language(body: Language, found: ParentSide, s: S) -> dict:
    found.parent.lang = body.lang
    s.families.save(found.family)
    return {"lang": body.lang}


@app.put("/api/guard/consent")
def set_consent(body: Consent, found: ParentSide, s: S) -> dict:
    found.parent.drill_consent = body.agreed
    s.families.save(found.family)
    if not body.agreed:
        for invite in s.families.timeline(found.family).invites:
            if invite.parent_id == found.parent.id:
                s.families.forget(found.family.id, invite.id)
    return {"agreed": body.agreed}


# --- forward and check ---------------------------------------------------------------------


async def _check(
    s: Services, found: Access, text: str, via: str, parent_id: str | None = None
) -> dict:
    parent = pick_parent(found, parent_id)
    verdict = await check_message(text, s.judge, s.cues)
    check = MessageCheck(parent_id=parent.id, text=text, via=via, verdict=verdict)
    s.families.record(found.family.id, check)
    told = None
    if verdict.level is RiskLevel.DANGER:
        alert = await s.alerts.raise_alert(found.family, parent, verdict, "message", check.id)
        told = {"name": found.family.guardian.name, "delivered": reached(alert)}
    return {
        "check": check,
        "warning": warning_for(verdict.kind, parent.lang)
        if verdict.level is not RiskLevel.SAFE
        else None,
        "told": told,
    }


def _limit_checks(s: Services, request: Request) -> None:
    if not s.check_limit.allow(caller_ip(request)):
        raise HTTPException(429, "That's a lot of checks. Wait a few minutes and try again.")


@app.post("/api/checks", status_code=201)
async def check_text(body: NewCheck, request: Request, found: Anyone, s: S) -> dict:
    _limit_checks(s, request)
    return await _check(s, found, body.text.strip() or body.text, "text", body.parent_id)


@app.post("/api/checks/file", status_code=201)
async def check_file(
    request: Request, found: Anyone, s: S, file: Annotated[UploadFile, File()]
) -> dict:
    _limit_checks(s, request)
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "That file is over 8 MB. Send a smaller one.")
    if file.content_type in FORMATS:
        if s.screens is None:
            raise HTTPException(503, "Screenshots can't be read right now. Paste the text instead.")
        home = found.parent or found.family.parents[0]
        text, via = await s.screens.read(data, home.lang), "screenshot"
    elif (file.content_type or "").startswith(("audio/", "video/")):
        if s.settings.ears_engine == "scripted":
            raise HTTPException(503, "Recordings can't be read right now. Type what they said.")
        try:
            if s.settings.ears_engine in PAID_EARS and not s.speech.left():
                raise HTTPException(503, "Today's listening time is used up. Type what they said.")
            pcm = await decode_to_pcm(data)
            s.speech.add(len(pcm) // 32_000)
        except UnreadableMedia as error:
            raise HTTPException(422, str(error)) from error
        home = found.parent.lang if found.parent else found.family.parents[0].lang
        ears = make_transcriber(
            s.settings.ears_engine,
            region=s.settings.region,
            sarvam_key=s.settings.sarvam_key,
            languages=call_languages(home),
        )
        speed = 4 if s.settings.ears_engine == "transcribe" else 0
        lines = {x.seq: x.text async for x in ears.stream(pace(pcm, speed=speed))}
        text, via = "\n".join(lines.values()), "recording"
    else:
        raise HTTPException(415, "Send a screenshot (PNG, JPEG, WebP) or a voice recording.")
    if not text:
        raise HTTPException(422, "No words found in that file. Try a clearer one.")
    return await _check(s, found, text[:8000], via)


# --- practice calls ------------------------------------------------------------------------


@app.get("/api/drills/scripts")
def drill_scripts() -> list[dict]:
    return [x.model_dump(include={"id", "title", "about"}) for x in list_scripts()]


@app.post("/api/drills", status_code=201)
def start_drill(body: StartDrill, found: ParentSide, s: S) -> dict:
    script = get_script(body.script_id)
    if script is None:
        raise HTTPException(404, "That practice call doesn't exist.")
    if not found.parent.drill_consent:
        raise HTTPException(409, "Turn on practice calls first.")
    for invite in s.families.timeline(found.family).invites:
        if invite.parent_id == found.parent.id and invite.script_id == script.id:
            s.families.forget(found.family.id, invite.id)
    drill = DrillSession(found.parent.id, script, found.parent.lang)
    turn = drill.start()
    while len(s.drills) >= MAX_DRILLS:
        s.drills.pop(next(iter(s.drills)))
    s.drills[drill.report.id] = (found.family.id, drill)
    return {"turn": turn}


@app.post("/api/drills/{drill_id}")
def answer_drill(drill_id: str, body: DrillReply, found: ParentSide, s: S) -> dict:
    family_id, drill = s.drills.get(drill_id, ("", None))
    if drill is None or family_id != found.family.id or drill.report.parent_id != found.parent.id:
        raise HTTPException(404, "This practice call is over. Start a new one.")
    turn = drill.hang_up() if body.action == "hang_up" else drill.reply(body.text)
    if turn.done:
        # What was said may be a real PIN typed by mistake, so digits are not kept.
        for step in turn.report.steps:
            step.parent = "".join("•" if c.isdigit() else c for c in step.parent)
        s.families.record(family_id, turn.report)
        del s.drills[drill_id]
    return {"turn": turn}


# --- live guard ----------------------------------------------------------------------------


@app.get("/api/voices/{name}")
def voice(name: str) -> FileResponse:
    if not re.fullmatch(r"[a-z]{2}-[0-9a-f]{16}\.mp3", name) or not (voice_folder / name).exists():
        raise HTTPException(404, "That recording doesn't exist.")
    headers = {"Cache-Control": "public, max-age=31536000, immutable"}
    return FileResponse(voice_folder / name, media_type="audio/mpeg", headers=headers)


@app.get("/api/samples/{sample_id}.wav")
def sample_audio(sample_id: str) -> FileResponse:
    sample = get_sample(sample_id)
    if sample is None:
        raise HTTPException(404, "That sample doesn't exist.")
    return FileResponse(sample.audio_path, media_type="audio/wav")


@app.websocket("/api/live")
async def live(socket: WebSocket) -> None:
    """The first message must be {"token": "..."}; tokens in URLs end up in access logs."""
    s: Services = socket.app.state.services
    await socket.accept()

    closed = False

    async def send(event) -> None:
        nonlocal closed
        if closed:
            return
        try:
            await socket.send_text(event.model_dump_json())
        except (WebSocketDisconnect, RuntimeError):
            closed = True

    async def refuse(message: str) -> None:
        await send(ErrorEvent(message=message))
        await socket.close(1008)

    try:
        async with asyncio.timeout(10):
            hello = await socket.receive_json()
            command = client_command_adapter.validate_json(await socket.receive_text())
        token = str(hello.get("token", "")) if isinstance(hello, dict) else ""
    except (TimeoutError, ValueError, KeyError, ValidationError):
        return await refuse("The app sent something unexpected. Reload the page.")
    except WebSocketDisconnect:
        return
    found = s.families.by_token(token)
    if found is None or found.parent is None or not isinstance(command, StartCommand):
        return await refuse("This link doesn't work any more. Ask for a new one.")
    sample = get_sample(command.sample) if command.sample else None
    if command.sample and sample is None:
        return await refuse("That sample doesn't exist.")
    if sample is None and s.settings.ears_engine == "scripted":
        return await refuse("Live listening is off on this server. Try a sample call.")
    if not s.call_limit.allow(caller_ip(socket)) or s.live_calls >= s.settings.max_live_calls:
        return await refuse("Beta Mode is busy right now. Try again in a minute.")

    if s.settings.ears_engine in PAID_EARS and not s.speech.left():
        return await refuse("Today's listening time is used up. It starts again tomorrow.")

    call = LiveCall(
        family=found.family,
        parent=found.parent,
        transcriber=make_transcriber(
            s.settings.ears_engine,
            region=s.settings.region,
            sarvam_key=s.settings.sarvam_key,
            languages=call_languages(found.parent.lang, *(x.lang for x in sample.lines))
            if sample
            else call_languages(found.parent.lang),
            sample=sample,
        ),
        judge=s.judge,
        reader=s.cues,
        families=s.families,
        alerts=s.alerts,
        send=send,
        sample=sample,
    )

    async def listen() -> None:
        with contextlib.suppress(WebSocketDisconnect, RuntimeError, ValidationError):
            while True:
                message = await socket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if data := message.get("bytes"):
                    if len(data) <= 64_000:
                        call.audio.push(data)
                elif text := message.get("text"):
                    if isinstance(client_command_adapter.validate_json(text), StopCommand):
                        break
        call.audio.close()

    began = time.monotonic()
    s.live_calls += 1
    listener, runner = asyncio.create_task(listen()), asyncio.create_task(call.run())
    try:
        limit = s.settings.max_call_seconds
        if s.settings.ears_engine in PAID_EARS:
            limit = min(limit, s.speech.left())
        async with asyncio.timeout(limit):
            # A sample has no audio from the browser, so leaving the page must stop it.
            await asyncio.wait({listener, runner}, return_when=asyncio.FIRST_COMPLETED)
            if sample and not runner.done():
                runner.cancel()
            await runner
    except asyncio.CancelledError:
        if not runner.cancelled():
            raise
    except TimeoutError:
        await send(ErrorEvent(message="This call has been running for a long time. Start again."))
    except Exception:
        log.exception("live call failed")
        await send(ErrorEvent(message="Beta Mode stopped listening. Tap to start again."))
    finally:
        s.live_calls -= 1
        s.speech.add(int(time.monotonic() - began))
        listener.cancel()
        with contextlib.suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()


# --- other ---------------------------------------------------------------------------------


@app.get("/api/benchmark")
def benchmark() -> dict:
    if not BENCHMARK.exists():
        raise HTTPException(404, "The benchmark hasn't been run yet.")
    return json.loads(BENCHMARK.read_text())


@app.post("/api/telegram")
async def telegram_webhook(
    request: Request, s: S, x_telegram_bot_api_secret_token: Annotated[str, Header()] = ""
) -> dict:
    expected = s.settings.telegram_secret
    if not s.bot or not expected:
        raise HTTPException(404)
    if not secrets.compare_digest(x_telegram_bot_api_secret_token, expected):
        raise HTTPException(403)
    await s.bot.handle(await request.json())
    return {"ok": True}
