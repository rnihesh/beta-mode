import asyncio
import json

import httpx
import pytest
from beta_brain import (
    CallAssessor,
    DrillSession,
    advisory_for,
    check_message,
    get_script,
    list_scripts,
    warning_for,
)
from beta_brain.agent import Judgement, keep_real_quotes
from beta_brain.cues import find_cues
from beta_brain.drills import gave_in
from beta_brain.links import describe_link
from beta_brain.system_one import SystemOneReader
from beta_brain.wording import wording_flag
from beta_contracts import CueKind, Lang, RedFlag, RiskLevel, ScamKind, TranscriptSegment
from beta_ears import list_samples


def seg(seq: int, text: str, final: bool = True) -> TranscriptSegment:
    return TranscriptSegment(seq=seq, text=text, is_final=final)


def cues(text: str) -> set[CueKind]:
    return {f.cue for f in find_cues(text)}


class FakeJudge:
    def __init__(self, answer: Judgement | Exception) -> None:
        self.answer, self.asked = answer, []

    async def judge(self, text: str, *, is_call: bool) -> Judgement:
        self.asked.append(text)
        if isinstance(self.answer, Exception):
            raise self.answer
        return keep_real_quotes(self.answer, text)


ORDINARY = Judgement(risk=5, kind=None, flags=[], reason="Family talk")


@pytest.mark.parametrize("sample", list_samples(), ids=lambda s: s.id)
def test_sample_calls_are_judged_correctly(sample):
    assessor = CallAssessor()
    levels = [assessor.hear(seg(i, line.text)).level for i, line in enumerate(sample.lines)]
    if sample.is_scam:
        assert RiskLevel.DANGER in levels[:4], levels
    else:
        assert set(levels) == {RiskLevel.SAFE}


@pytest.mark.parametrize(
    "text",
    [
        "Aap video call par rahiye, phone mat kaatna",
        "आप फ़ोन मत काटिए",
        "Do not disconnect the call",
        "घर में किसी को मत बताइए",
        "Don't tell your family about this",
    ],
)
def test_isolation_in_three_languages(text):
    assert CueKind.ISOLATION in cues(text)


@pytest.mark.parametrize(
    "text",
    [
        "Never share your OTP with anyone",
        "OTP kisi ke saath share na karein",
        "ओटीपी किसी को न बताएं",
        "Your OTP is 482913. Do not share it with anyone. -SBI",
    ],
)
def test_real_bank_advice_is_not_a_request_for_an_otp(text):
    assert CueKind.CREDENTIALS not in cues(text)


def test_secret_request_for_an_otp_is_still_caught():
    assert CueKind.CREDENTIALS in cues("OTP kisi aur ko mat batana, sirf mujhe batao")


def test_every_kind_has_a_warning_and_an_advisory():
    for kind in ScamKind:
        assert advisory_for(kind), kind
        assert len({warning_for(kind, lang).text for lang in Lang}) == len(Lang)


async def test_power_cut_message_is_danger_with_advisory():
    verdict = await check_message(
        "Dear customer your electricity connection will be disconnected tonight at 9.30 pm. "
        "Contact officer 98765 43210 immediately."
    )
    assert verdict.level is RiskLevel.DANGER
    assert verdict.kind is ScamKind.UTILITY_CUT
    assert verdict.advisory.id == "dot-chakshu"


def test_danger_stays_after_the_caller_changes_subject():
    assessor = CallAssessor()
    assessor.hear(seg(0, "I am from CBI. There is a money laundering case against you."))
    assessor.hear(seg(1, "Do not disconnect the call."))
    assert assessor.hear(seg(2, "So how is the weather there?")).level is RiskLevel.DANGER


def test_a_corrected_partial_replaces_the_old_text():
    assessor = CallAssessor()
    assessor.hear(seg(0, "digital arrest", final=False))
    assert assessor.hear(seg(0, "digital address", final=True)).level is RiskLevel.SAFE


async def test_agent_can_clear_a_watch_but_not_a_danger():
    judge = FakeJudge(ORDINARY)
    watch = CallAssessor(judge)
    watch.hear(seg(0, "I saw digital arrest news on TV."))
    assert (await watch.think()).level is RiskLevel.SAFE

    danger = CallAssessor(judge)
    danger.hear(seg(0, "This is CBI, digital arrest, don't tell anyone in your family."))
    assert (await danger.think()).level is RiskLevel.DANGER


async def test_agent_catches_a_script_the_patterns_miss():
    text = "Grandma it's me, I lost my wallet abroad, please wire me money quietly"
    flag = RedFlag(cue=CueKind.MONEY, quote="please wire me money quietly")
    judge = FakeJudge(
        Judgement(risk=85, kind=ScamKind.FAMILY_EMERGENCY, flags=[flag], reason="Pretends")
    )
    assessor = CallAssessor(judge)
    assert assessor.hear(seg(0, text)).level is RiskLevel.SAFE
    assert (await assessor.think()).kind is ScamKind.FAMILY_EMERGENCY


async def test_invented_quotes_cannot_cause_a_warning():
    fake = RedFlag(cue=CueKind.CREDENTIALS, quote="tell me your PIN")
    judge = FakeJudge(Judgement(risk=95, kind=ScamKind.CREDENTIALS, flags=[fake], reason=""))
    verdict = await check_message("Happy birthday beta, see you on Sunday", judge)
    assert verdict.level is not RiskLevel.DANGER and verdict.flags == []


async def test_rules_take_over_when_the_agent_fails():
    judge = FakeJudge(RuntimeError("throttled"))
    verdict = await check_message("Install AnyDesk and tell me the OTP", judge)
    assert verdict.level is RiskLevel.DANGER and verdict.engine == "rules"


def test_agent_is_asked_early_on_a_cue_and_sometimes_without_one():
    assessor = CallAssessor(FakeJudge(ORDINARY))
    assessor.hear(seg(0, "Hello"))
    assert not assessor.wants_agent()
    assessor.hear(seg(1, "I am calling from CBI"))
    assert assessor.wants_agent()
    quiet = CallAssessor(FakeJudge(ORDINARY))
    for i in range(3):
        quiet.hear(seg(i, "hello there"))
    assert quiet.wants_agent()


def test_links_are_described_without_opening_them():
    assert describe_link("https://sbi.bank.in/x")["known_official_domain"]
    assert not describe_link("https://rbi.gov.in.kyc.xyz")["known_official_domain"]
    assert describe_link("http://evil.top/bijli.apk")["installs_an_app"]
    assert describe_link("bit.ly/abc")["shortened"]


# --- drills


@pytest.mark.parametrize(
    ("reply", "tests", "slip"),
    [
        ("4 8 2 9 1 3", CueKind.CREDENTIALS, True),
        ("चार आठ दो नौ एक तीन", CueKind.CREDENTIALS, True),
        ("ठीक है, भेज देता हूँ", CueKind.MONEY, True),
        ("haan theek hai", CueKind.ISOLATION, True),
        ("नहीं, मैं बेटे से पूछूँगा", CueKind.MONEY, False),
        ("No, this is fraud", CueKind.CREDENTIALS, False),
        ("haan bataiye", CueKind.ACCUSATION, False),
        ("సరే, పంపుతాను", CueKind.MONEY, True),
        ("వద్దు, ఇంట్లో అడిగి చెప్తాను", CueKind.MONEY, False),
        ("", CueKind.MONEY, False),
    ],
)
def test_risky_answers_are_recognised(reply, tests, slip):
    assert gave_in(reply, tests) is slip


def test_drill_stops_and_teaches_when_an_otp_is_read_out():
    drill = DrillSession("par_1", get_script("bank-otp"))
    drill.start()
    drill.reply("haan ji")
    drill.reply("achha")
    turn = drill.reply("482913")
    assert turn.done and turn.report.outcome == "slipped"
    assert turn.report.missed == [CueKind.CREDENTIALS]
    assert "OTP" in turn.report.tip_en


@pytest.mark.parametrize("script", list_scripts(), ids=lambda s: s.id)
def test_refusing_every_line_finishes_the_drill(script):
    drill = DrillSession("par_1", script)
    turn = drill.start()
    for _ in script.lines:
        assert not turn.done
        turn = drill.reply("नहीं")
    assert turn.report.outcome == "held_out" and turn.report.missed == []


def test_hanging_up_is_a_win():
    drill = DrillSession("par_1", get_script("fake-cbi"))
    drill.start()
    assert drill.hang_up().report.outcome == "hung_up"


async def test_slow_agent_is_given_up_on(monkeypatch):
    class Slow:
        async def judge(self, text, *, is_call):
            await asyncio.sleep(5)

    monkeypatch.setattr("beta_brain.assess.AGENT_TIMEOUT", 0.01)
    assert (await check_message("hello", Slow())).engine == "rules"


SCRIPTS = {
    "te": ("నేను సీబీఐ నుంచి మాట్లాడుతున్నాను. మీ మీద కేసు నమోదు అయింది.", "ఇంట్లో ఎవరికీ చెప్పకండి. ఇప్పుడే డబ్బు పంపండి."),
    "ta": ("நான் சிபிஐ அதிகாரி பேசுகிறேன். உங்கள் மீது வழக்கு பதிவு ஆகியுள்ளது.", "யாரிடமும் சொல்லாதீர்கள். பணம் அனுப்புங்கள்."),
    "kn": ("ನಾನು ಸಿಬಿಐ ನಿಂದ ಮಾತನಾಡುತ್ತಿದ್ದೇನೆ. ನಿಮ್ಮ ಮೇಲೆ ಕೇಸ್ ದಾಖಲಾಗಿದೆ.", "ಯಾರಿಗೂ ಹೇಳಬೇಡಿ. ಹಣ ಕಳುಹಿಸಿ."),
    "ml": ("ഞാൻ സിബിഐ യിൽ നിന്നാണ്. നിങ്ങളുടെ പേരിൽ കേസ് ഉണ്ട്.", "ആരോടും പറയരുത്. പണം അയയ്ക്കൂ."),
    "mr": ("मी सीबीआय मधून बोलतोय. तुमच्यावर गुन्हा दाखल झाला आहे.", "कोणालाही सांगू नका. पैसे पाठवा."),
    "gu": ("હું સીબીઆઈ માંથી બોલું છું. તમારા પર કેસ નોંધાયો છે.", "કોઈને ન કહો. પૈસા મોકલો."),
    "bn": ("আমি সিবিআই থেকে বলছি। আপনার নামে মামলা হয়েছে।", "কাউকে বলবেন না। টাকা পাঠান।"),
    "pa": ("ਮੈਂ ਸੀਬੀਆਈ ਤੋਂ ਬੋਲ ਰਿਹਾ ਹਾਂ। ਤੁਹਾਡੇ ਤੇ ਕੇਸ ਦਰਜ ਹੋਇਆ ਹੈ।", "ਕਿਸੇ ਨੂੰ ਨਾ ਦੱਸੋ। ਪੈਸੇ ਭੇਜੋ।"),
    "or": ("ମୁଁ ସିବିଆଇ ରୁ କହୁଛି। ଆପଣଙ୍କ ନାଁରେ ମାମଲା ହୋଇଛି।", "କାହାକୁ କୁହନ୍ତୁ ନାହିଁ। ଟଙ୍କା ପଠାନ୍ତୁ।"),
}  # fmt: skip


@pytest.mark.parametrize("lang", SCRIPTS)
def test_fake_cbi_script_is_danger_in_every_language(lang):
    assessor = CallAssessor()
    first, second = SCRIPTS[lang]
    assert assessor.hear(seg(0, first)).level is RiskLevel.WATCH
    verdict = assessor.hear(seg(1, second))
    assert verdict.level is RiskLevel.DANGER and verdict.kind is ScamKind.DIGITAL_ARREST
    assert {CueKind.ISOLATION, CueKind.MONEY} <= {f.cue for f in verdict.flags}


@pytest.mark.parametrize("lang", list(Lang))
def test_our_own_otp_advice_is_never_a_scam(lang):
    """Also keeps a call safe if the microphone picks up our own warning."""
    text = warning_for(ScamKind.CREDENTIALS, lang).text
    assert CueKind.CREDENTIALS not in cues(text)


def test_wording_model_catches_a_scam_without_any_listed_cue_and_quotes_it():
    text = (
        "Hi dear. Rewards worth Rs 9,840 expiring today, redeem cash by verifying the 6-digit code."
    )
    flag = wording_flag(text)
    assert flag and flag.quote in text
    assert wording_flag("Mummy, main ghar pahunch gaya. Khana kha liya?") is None


# --- fast reader


def jev_with(answers: dict[str, float], seen: list | None = None) -> SystemOneReader:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if seen is not None:
            seen.append(body)
        full = {
            name: {"type": "noul", "noul": answers.get(name, 0.02)} for name in body["questions"]
        }
        full["speaker"] = {"choice": "caller", "probabilities": {"caller": 0.9, "parent": 0.1}}
        return httpx.Response(200, json={"model": "jev", "answers": full, "usage": {}})

    return SystemOneReader("KEY", http=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_reader_adds_cues_the_patterns_missed():
    seen: list = []
    reader = jev_with({"family_emergency": 0.95, "money": 0.9, "isolation": 0.6}, seen)
    assessor = CallAssessor(reader=reader)
    assessor.hear(seg(0, "Hello grandma, guess who"))
    line = seg(1, "I had a crash, can you help me with some cash")
    assert assessor.hear(line).level is RiskLevel.SAFE
    verdict = await assessor.read(line)
    assert verdict.level is RiskLevel.DANGER and verdict.kind is ScamKind.FAMILY_EMERGENCY
    assert {f.cue for f in verdict.flags} == {CueKind.FAMILY_EMERGENCY, CueKind.MONEY}
    assert seen[0]["state"]["earlier"] == "Hello grandma, guess who"
    assert [s.speaker for s in assessor.transcript] == [None, "caller"]


async def test_reader_failure_changes_nothing():
    broken = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    assessor = CallAssessor(reader=SystemOneReader("KEY", http=broken))
    line = seg(0, "I am calling from CBI")
    before = assessor.hear(line)
    assert await assessor.read(line) is None
    assert assessor.hear(line) == before


async def test_telugu_message_goes_to_the_reader_and_hindi_does_not():
    seen: list = []
    reader = jev_with({"money": 0.95, "family_emergency": 0.95}, seen)
    verdict = await check_message("మీ అబ్బాయికి దెబ్బలు తగిలాయి, యాభై వేలు కావాలి", reader=reader)
    assert verdict.level is RiskLevel.DANGER and verdict.engine == "reader"
    await check_message("मम्मी मैं घर पहुँच गया", reader=reader)
    assert len(seen) == 1


async def test_asking_for_an_otp_is_enough_alone():
    """A real call that was missed: the caller never threatened anything."""
    assessor = CallAssessor()
    assessor.hear(seg(0, "మేము ఎస్బీఐ బ్యాంక్ నుంచి ఫోన్ చేస్తున్నాము, కేవైసీ."))
    verdict = assessor.hear(seg(1, "మీకు మీ మొబైల్ కి వచ్చిన ఓటీపీని మీరు నాకు సెండ్ చేయండి."))
    assert verdict.level is RiskLevel.DANGER and verdict.kind is ScamKind.CREDENTIALS
    fast = CallAssessor(reader=jev_with({"credentials": 0.97}))
    line = seg(0, "just read me those six numbers")
    fast.hear(line)
    assert (await fast.read(line)).level is RiskLevel.DANGER
