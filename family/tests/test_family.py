import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import boto3
import httpx
import pytest
from beta_contracts import (
    Alert,
    AlertState,
    CueKind,
    DeliveryState,
    Guardian,
    Lang,
    RedFlag,
    ScamKind,
    TranscriptSegment,
    Verdict,
)
from beta_family import app as app_module
from beta_family.alerts import Alerts, AlertSteps, LocalWorkflow, StepFunctionsWorkflow
from beta_family.budget import DailyBudget, OverBudget, RateLimit
from beta_family.channels import Email, Telegram
from beta_family.families import Families
from beta_family.live import hide_codes
from beta_family.store import DynamoStore, SqliteStore
from beta_family.telegram_bot import TelegramBot
from fastapi.testclient import TestClient
from moto import mock_aws

DANGER = Verdict(
    risk=90,
    level="danger",
    kind=ScamKind.DIGITAL_ARREST,
    flags=[RedFlag(cue=CueKind.ISOLATION, quote="phone <b>mat</b> kaatna")],
)


@pytest.fixture
def sqlite(tmp_path):
    return SqliteStore(str(tmp_path / "t.db"))


@pytest.fixture
def dynamo(monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "testing")
    with mock_aws():
        boto3.client("dynamodb", region_name="ap-south-1").create_table(
            TableName="t",
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        yield DynamoStore("t", "ap-south-1")


@pytest.fixture(params=["sqlite", "dynamo"])
def store(request):
    return request.getfixturevalue(request.param)


@pytest.fixture
def families(sqlite):
    return Families(sqlite, 30)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "app.db"))
    for name in ("EARS_ENGINE", "BRAIN_ENGINE", "STORE", "WORKFLOW", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    # Sample calls take 30 s of real time; tests replay them instantly.
    monkeypatch.setattr(
        "beta_ears.factory.ScriptedTranscriber",
        lambda sample: __import__("beta_ears.scripted", fromlist=["x"]).ScriptedTranscriber(
            sample, speed=500
        ),
    )
    with TestClient(app_module.app) as test_client:
        yield test_client


@pytest.fixture
def inbox(client):
    codes: dict[str, str] = {}

    async def send(to, code):
        codes[to] = code

    client.app.state.services.login.send = send
    return codes


@pytest.fixture
def home(client, inbox):
    ask = {"email": "Asha@Example.in", "guardian_name": "Asha", "parent_name": "Papa",
           "parent_phone": "+91 90000 00001"}  # fmt: skip
    assert client.post("/api/families", json=ask).status_code == 202
    code = {"email": "asha@example.in", "code": inbox["asha@example.in"]}
    made = client.post("/api/login/verify", json=code).json()
    parent = made["family"]["parents"][0]
    return {
        "child": {"Authorization": f"Bearer {made['token']}"},
        "parent": {"Authorization": f"Bearer {parent['guard_token']}"},
        "guard_token": parent["guard_token"],
    }


class FakeChannel:
    name = "telegram"

    def __init__(self):
        self.told: list[str] = []

    async def send(self, guardian, alert):
        from beta_contracts import Delivery

        self.told.append(guardian.name)
        return Delivery(channel="telegram", state=DeliveryState.SENT)


# --- store


def test_stores_save_list_newest_first_and_delete(store):
    for n in range(3):
        store.put("call", "fam", f"c{n}", {"n": n})
        time.sleep(0.003)
    store.put("call", "other", "c9", {"n": 9})
    store.put("call", "fam", "c0", {"n": 0, "edited": True})
    assert [d["n"] for d in store.list("call", "fam")] == [2, 1, 0]
    assert store.get("call", "fam", "c0")["edited"]
    store.delete("call", "fam", "c0")
    assert store.get("call", "fam", "c0") is None


def test_sqlite_survives_many_threads(sqlite):
    def work(n: int) -> int:
        for i in range(40):
            sqlite.put("call", f"fam{n}", f"c{i}", {"i": i})
            sqlite.get("call", f"fam{n}", f"c{i}")
        return len(sqlite.list("call", f"fam{n}"))

    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(work, range(8))) == [40] * 8


def test_old_items_disappear(store, monkeypatch):
    store.put("call", "fam", "c", {"n": 1}, days=30)
    later = time.time() + 31 * 86_400
    monkeypatch.setattr("beta_family.store.time.time", lambda: later)
    assert store.get("call", "fam", "c") is None
    assert store.list("call", "fam") == []


def test_links_open_the_right_side(families):
    token, family = families.create("Asha", "Papa", "", Lang.HINDI)
    assert families.by_token(token).parent is None
    assert families.by_token(family.parents[0].guard_token).parent.name == "Papa"
    assert families.by_token("nope") is None


# --- alerts


async def test_backup_is_told_only_when_nobody_answers(families):
    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    family.backup = Guardian(name="Ravi")
    families.save(family)
    channel = FakeChannel()
    alerts = Alerts(families, LocalWorkflow(AlertSteps(families, [channel]), 0))
    first = await alerts.raise_alert(family, family.parents[0], DANGER, "call", "c1")
    await asyncio.sleep(0.05)
    assert channel.told == ["Asha", "Ravi"]
    assert families.find(Alert, family.id, first.id).state is AlertState.ESCALATED

    slow = Alerts(families, LocalWorkflow(AlertSteps(families, [channel]), 0.05))
    second = await slow.raise_alert(family, family.parents[0], DANGER, "call", "c2")
    slow.acknowledge(family.id, second.id)
    await asyncio.sleep(0.1)
    assert channel.told == ["Asha", "Ravi", "Asha"]


async def test_a_broken_workflow_still_leaves_the_alert_on_the_page(families):
    class Broken:
        async def run(self, alert):
            raise RuntimeError

    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    await Alerts(families, Broken()).raise_alert(family, family.parents[0], DANGER, "call", "c")
    assert len(families.timeline(family).alerts) == 1


async def test_step_functions_gets_ids_and_not_the_transcript():
    calls = []

    class Client:
        def start_execution(self, **kwargs):
            calls.append(kwargs)

    alert = Alert(
        family_id="fam_1", parent_id="p", parent_name="Papa", source="call", source_id="c", verdict=DANGER
    )  # fmt: skip
    await StepFunctionsWorkflow("arn", "ap-south-1", 60, Client()).run(alert)
    assert calls[0]["name"] == alert.id and "kaatna" not in calls[0]["input"]


def telegram_with(handler) -> Telegram:
    return Telegram("TOKEN", httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_telegram_message_is_escaped_and_has_a_button():
    seen = []

    def handler(request):
        seen.append(__import__("json").loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": {}})

    alert = Alert(
        family_id="fam_1", parent_id="p", parent_name="Papa", parent_phone="+919000000001",
        source="call", source_id="c", verdict=DANGER,
    )  # fmt: skip
    sent = await telegram_with(handler).send(Guardian(name="A", telegram_chat_id="5"), alert)
    assert sent.state is DeliveryState.SENT
    assert "&lt;b&gt;mat" in seen[0]["text"] and "+919000000001" in seen[0]["text"]
    data = seen[0]["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
    assert len(data.encode()) <= 64


async def test_telegram_tries_again_after_a_blip():
    tries = []

    def handler(request):
        tries.append(1)
        if len(tries) == 1:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"ok": True, "result": {}})

    alert = Alert(
        family_id="f", parent_id="p", parent_name="Papa", source="call", source_id="c", verdict=DANGER
    )  # fmt: skip
    sent = await telegram_with(handler).send(Guardian(name="A", telegram_chat_id="5"), alert)
    assert sent.state is DeliveryState.SENT and len(tries) == 2


async def test_telegram_failure_never_leaks_the_token(caplog):
    def handler(request):
        raise httpx.ConnectError("boom", request=request)

    alert = Alert(
        family_id="f", parent_id="p", parent_name="Papa", source="call", source_id="c", verdict=DANGER
    )  # fmt: skip
    sent = await telegram_with(handler).send(Guardian(name="A", telegram_chat_id="5"), alert)
    assert sent.state is DeliveryState.FAILED
    assert "TOKEN" not in caplog.text + sent.detail


async def test_bot_links_a_chat_and_only_accepts_its_own_alerts(families):
    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    replies = []

    def handler(request):
        replies.append(__import__("json").loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": {}})

    alerts = Alerts(families, LocalWorkflow(AlertSteps(families, []), 60))
    bot = TelegramBot(telegram_with(handler), families, alerts)
    await bot.handle({"message": {"chat": {"id": 5}, "text": f"/start {family.link_code}"}})
    assert families.get(family.id).guardian.telegram_chat_id == "5"
    alert = await alerts.raise_alert(family, family.parents[0], DANGER, "call", "c")
    press = {"id": "q", "data": f"ack:{family.id}:{alert.id}", "from": {"id": 666}}
    await bot.handle({"callback_query": press})
    assert families.find(Alert, family.id, alert.id).state is AlertState.OPEN
    await bot.handle({"callback_query": press | {"from": {"id": 5}}})
    assert families.find(Alert, family.id, alert.id).state is AlertState.ACKNOWLEDGED


def test_each_telegram_code_links_one_person_once(families):
    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    families.set_backup(family, "Ravi", "")
    mine, theirs = family.link_code, family.backup_code
    assert families.link_chat(theirs, "7").guardian.telegram_chat_id == ""
    assert families.get(family.id).backup.telegram_chat_id == "7"
    assert families.link_chat(theirs, "666") is None
    assert families.link_chat(mine, "5").guardian.telegram_chat_id == "5"
    assert families.link_chat(mine, "666") is None


def test_a_new_backup_does_not_inherit_the_old_chat(families):
    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    families.set_backup(family, "Ravi", "")
    family = families.link_chat(family.backup_code, "7")
    families.set_backup(family, "Ravi", "")
    assert family.backup.telegram_chat_id == "7"
    old = family.backup_code
    families.set_backup(family, "Meena", "")
    assert family.backup.telegram_chat_id == "" and families.link_chat(old, "7") is None
    current = family.backup_code
    families.set_backup(family, "", "")
    assert family.backup is None and families.link_chat(current, "7") is None


async def test_bot_accepts_a_pasted_code_and_explains_a_bare_start(families):
    _, family = families.create("Asha", "Papa", "", Lang.HINDI)
    replies = []

    def handler(request):
        replies.append(__import__("json").loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True, "result": {}})

    bot = TelegramBot(telegram_with(handler), families, Alerts(families, None))
    for text in ("/start", "hello there", family.link_code):
        await bot.handle({"message": {"chat": {"id": 5}, "text": text}})
    assert "code" in replies[0] and "code" in replies[1]
    assert replies[2].startswith("Connected")
    assert families.get(family.id).guardian.telegram_chat_id == "5"


async def test_email_failure_is_reported():
    class Ses:
        def send_email(self, **kwargs):
            raise RuntimeError("not verified")

    alert = Alert(
        family_id="f", parent_id="p", parent_name="Papa", source="call", source_id="c", verdict=DANGER
    )  # fmt: skip
    sent = await Email("a@b.in", "ap-south-1", "", Ses()).send(
        Guardian(name="A", email="c@d.in"), alert
    )
    assert sent.state is DeliveryState.FAILED


# --- limits


def test_budget_and_rate_limit():
    budget = DailyBudget(1)
    budget.spend()
    with pytest.raises(OverBudget):
        budget.spend()
    limit = RateLimit(2, 60)
    assert [limit.allow("ip") for _ in range(3)] == [True, True, False]
    assert limit.allow("other")


# --- API


def play(client, token: str, sample: str) -> list[dict]:
    with client.websocket_connect("/api/live") as socket:
        socket.send_json({"token": token})
        socket.send_json({"type": "start", "sample": sample})
        events = []
        while not events or events[-1]["type"] not in ("ended", "error"):
            events.append(socket.receive_json())
        return events


def test_scam_call_warns_the_parent_and_alerts_the_child(client, home):
    events = play(client, home["guard_token"], "digital-arrest")
    warnings = [e for e in events if e["type"] == "warning"]
    assert warnings and warnings[0]["warning"]["kind"] == "digital_arrest"
    assert warnings[0]["warning"]["lang"] == "hi"
    assert [e["guardian_name"] for e in events if e["type"] == "alert"] == ["Asha"]
    page = client.get("/api/family", headers=home["child"]).json()["timeline"]
    assert len(page["alerts"]) == 1
    assert page["alerts"][0]["verdict"]["advisory"]["id"] == "pib-digital-arrest"
    assert page["calls"][0]["warned"] and page["calls"][0]["ended_at"]


def test_family_call_stays_quiet(client, home):
    events = play(client, home["guard_token"], "wedding")
    assert not [e for e in events if e["type"] in ("warning", "alert")]


def test_live_socket_refuses_bad_links_and_live_audio_without_an_engine(client, home):
    assert play(client, "wrong", "wedding")[-1]["type"] == "error"
    with client.websocket_connect("/api/live") as socket:
        socket.send_json({"token": home["guard_token"]})
        socket.send_json({"type": "start"})
        assert "off on this server" in socket.receive_json()["message"]


def test_forwarded_scam_alerts_the_child_and_can_be_deleted(client, home):
    reply = client.post(
        "/api/checks",
        headers=home["parent"],
        json={"text": "Your electricity will be disconnected tonight. Call officer 9876543210"},
    ).json()
    assert reply["check"]["verdict"]["level"] == "danger" and reply["told"]["name"] == "Asha"
    check_id = reply["check"]["id"]
    assert client.delete(f"/api/family/items/{check_id}", headers=home["child"]).status_code == 204
    page = client.get("/api/family", headers=home["child"]).json()["timeline"]
    assert page["checks"] == [] and page["alerts"] == []


def test_parent_link_cannot_read_the_family_page(client, home):
    assert client.get("/api/family", headers=home["parent"]).status_code == 403
    assert client.get("/api/guard", headers=home["child"]).status_code == 403
    assert "guard_token" not in client.get("/api/guard", headers=home["parent"]).text
    assert client.get("/api/family").status_code == 401


def test_drill_needs_consent_then_reports_without_digits(client, home):
    ask = {"script_id": "bank-otp"}
    assert client.post("/api/family/invites", headers=home["child"], json=ask).status_code == 409
    client.put("/api/guard/consent", headers=home["parent"], json={"agreed": True})
    assert client.post("/api/family/invites", headers=home["child"], json=ask).status_code == 201
    turn = client.post("/api/drills", headers=home["parent"], json=ask).json()["turn"]
    drill = f"/api/drills/{turn['report']['id']}"
    for text in ("haan ji", "achha", "mera code 482913 hai"):
        turn = client.post(drill, headers=home["parent"], json={"text": text}).json()["turn"]
    assert turn["done"] and turn["report"]["outcome"] == "slipped"
    page = client.get("/api/family", headers=home["child"])
    assert "482913" not in page.text
    assert page.json()["timeline"]["drills"][0]["missed"] == ["credentials"]
    assert page.json()["timeline"]["invites"] == []


def test_deleting_the_family_kills_every_link(client, home):
    assert client.delete("/api/family", headers=home["child"]).status_code == 204
    assert client.get("/api/family", headers=home["child"]).status_code == 401
    assert client.get("/api/guard", headers=home["parent"]).status_code == 401


def test_files_that_cannot_be_read_get_a_useful_answer(client, home):
    def send(kind):
        files = {"file": ("x", b"data", kind)}
        return client.post("/api/checks/file", headers=home["parent"], files=files)

    assert send("image/png").status_code in (422, 503)  # 503 where Tesseract is missing
    assert send("application/pdf").status_code == 415


def test_telegram_webhook_is_closed_without_a_secret(client):
    assert client.post("/api/telegram", json={}).status_code == 404


def test_report_is_ready_to_paste_into_chakshu(client, home):
    text = "बिजली आज रात कट जाएगी। Call officer 98765 43210 now http://bijli-bill.top/pay"
    sent = client.post("/api/checks", headers=home["parent"], json={"text": text}).json()
    item = f"/api/family/items/{sent['check']['id']}"
    ask = {"sender": "+91 98765 43210", "medium": "SMS"}
    draft = client.post(f"{item}/report", headers=home["child"], json=ask).json()
    assert draft["category"].startswith("KYC and Payment")
    assert draft["phone_numbers"] == ["9876543210"]
    assert draft["links"] == ["http://bijli-bill.top/pay"]
    assert len(draft["details"]) >= 30 and draft["details"].isascii()
    assert draft["sms_1909"].startswith("sms:1909?&body=") and draft["needs_screenshot"]
    filed = {"portal": "chakshu", "reference": "SFC123"}
    assert client.post(f"{item}/filed", headers=home["child"], json=filed).status_code == 201
    page = client.get("/api/family", headers=home["child"]).json()["timeline"]
    assert page["complaints"][0]["reference"] == "SFC123"
    client.delete(item, headers=home["child"])
    assert client.get("/api/family", headers=home["child"]).json()["timeline"]["complaints"] == []


def test_parent_can_switch_to_telugu(client, home):
    client.put("/api/guard/language", headers=home["parent"], json={"lang": "te"})
    events = play(client, home["guard_token"], "telugu-cbi")
    warning = next(e["warning"] for e in events if e["type"] == "warning")
    assert warning["lang"] == "te" and "మోసం" in warning["text"]


def test_voice_files_cannot_escape_their_folder(client):
    assert client.get("/api/voices/..%2Fwarnings.json").status_code == 404


def test_digits_said_after_an_otp_request_are_not_kept():
    lines = ["Call from 1800 1234", "Tell me the OTP", "1 2 5 6"]
    transcript = [TranscriptSegment(seq=i, text=t) for i, t in enumerate(lines)]
    flag = RedFlag(cue=CueKind.CREDENTIALS, quote=lines[1], segment_seq=1)
    kept = hide_codes(transcript, Verdict(risk=60, level="danger", flags=[flag]))
    assert [s.text for s in kept] == [lines[0], lines[1], "• • • •"]
    assert hide_codes(transcript, None) == transcript


# --- sign-in


def test_family_is_made_only_after_the_emailed_code(client, inbox):
    ask = {"email": "ravi@example.in", "guardian_name": "Ravi", "parent_name": "Amma"}
    client.post("/api/families", json=ask)
    code = inbox["ravi@example.in"]
    wrong = "000000" if code != "000000" else "111111"
    bad = client.post("/api/login/verify", json={"email": "ravi@example.in", "code": wrong})
    assert bad.status_code == 401
    good = client.post("/api/login/verify", json={"email": "ravi@example.in", "code": code})
    token = good.json()["token"]
    page = client.get("/api/family", headers={"Authorization": f"Bearer {token}"})
    assert page.json()["timeline"]["family"]["guardian"]["email"] == "ravi@example.in"
    again = client.post("/api/login/verify", json={"email": "ravi@example.in", "code": code})
    assert again.status_code == 401


def test_sign_in_sends_a_code_only_to_a_known_email(client, home, inbox):
    inbox.clear()
    assert client.post("/api/login", json={"email": "nobody@example.in"}).status_code == 202
    assert inbox == {}
    client.post("/api/login", json={"email": "asha@example.in"})
    reply = client.post(
        "/api/login/verify", json={"email": "asha@example.in", "code": inbox["asha@example.in"]}
    ).json()
    assert reply["token"] != home["child"]["Authorization"].split()[1]
    assert (
        client.get("/api/family", headers={"Authorization": f"Bearer {reply['token']}"}).status_code
        == 200
    )


def test_a_code_stops_working_after_five_wrong_tries(families, sqlite):
    import asyncio as aio

    from beta_family.login import Login

    sent = {}

    async def send(to, code):
        sent[to] = code

    login = Login(sqlite, families, send)
    aio.run(login.start("a@b.in", {"guardian_name": "A", "parent_name": "P",
                                   "parent_phone": "", "parent_lang": "hi"}))  # fmt: skip
    for _ in range(5):
        assert login.verify("a@b.in", "999999" if sent["a@b.in"] != "999999" else "888888") is None
    assert login.verify("a@b.in", sent["a@b.in"]) is None


def test_demo_family_works_but_has_no_email_to_sign_in_with(client):
    made = client.post("/api/demo").json()
    headers = {"Authorization": f"Bearer {made['token']}"}
    assert (
        client.get("/api/family", headers=headers).json()["timeline"]["family"]["guardian"]["email"]
        == ""
    )


def test_a_new_code_gets_fresh_tries_but_guesses_are_capped_per_hour(families, sqlite, monkeypatch):
    import asyncio as aio

    from beta_family import login as login_module

    sent = {}

    async def send(to, code):
        sent[to] = code

    def wrong():
        return "999999" if sent["a@b.in"] != "999999" else "888888"

    login = login_module.Login(sqlite, families, send)
    monkeypatch.setattr(login_module, "RESEND_SECONDS", -1)
    signup = {"guardian_name": "A", "parent_name": "P", "parent_phone": "", "parent_lang": "hi"}
    aio.run(login.start("a@b.in", signup))
    for _ in range(5):
        login.verify("a@b.in", wrong())
    aio.run(login.start("a@b.in", signup | {"guardian_name": "Asha"}))
    _, family = login.verify("a@b.in", sent["a@b.in"])
    assert family.guardian.name == "Asha"

    monkeypatch.setattr(login_module, "MAX_GUESSES_PER_HOUR", 3)
    aio.run(login.start("c@d.in", signup))
    sent["a@b.in"] = sent["c@d.in"]
    for _ in range(3):
        login.verify("c@d.in", wrong())
    aio.run(login.start("c@d.in", signup))
    assert login.verify("c@d.in", sent["c@d.in"]) is None


def test_code_email_has_the_code_and_the_sign_in_both_ways():
    from beta_family.login import code_email

    text, html = code_email("482913", "https://beta.example.in")
    assert "482913" in text and "482913" in html
    assert 'src="https://beta.example.in/email-sign.png"' in html
