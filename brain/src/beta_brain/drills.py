"""Practice calls. A pretend scammer follows a script and stops at the first risky answer."""

import re
from functools import cache
from pathlib import Path

from beta_contracts import CueKind, DrillReport, DrillStep, Lang, now
from pydantic import BaseModel, TypeAdapter

from .text import fold
from .voices import voice_url

PATH = Path(__file__).parent / "data" / "drills.json"


class DrillLine(BaseModel):
    say: dict[Lang, str]
    tests: CueKind


class DrillScript(BaseModel):
    id: str
    title: str
    about: str
    lines: list[DrillLine]


class DrillTurn(BaseModel):
    """What the parent's screen should do next."""

    say: str = ""
    say_en: str = ""
    lang: Lang = Lang.HINDI
    audio: str = ""
    done: bool = False
    report: DrillReport


@cache
def list_scripts() -> tuple[DrillScript, ...]:
    return tuple(TypeAdapter(list[DrillScript]).validate_json(PATH.read_text()))


def get_script(script_id: str) -> DrillScript | None:
    return next((s for s in list_scripts() if s.id == script_id), None)


_REFUSE = re.compile(
    r"\b(no|not|never|won'?t|nahi+n?|nahin|mat|fraud|fake|scam|police ko|1930|complaint|"
    r"bete se|beti se|family|ghar walo?n?|bank (jaa?kar|jaunga|jaungi)|kaat rah[ai]|hang(ing)? up)\b"
    r"|नहीं|नही|मत|धोखा|फ्रॉड|फ्राड|बेटे से|बेटी से|घर वालों|बैंक जाकर|काट रह"
    r"|వద్దు|లేదు|కాదు|చెప్పను|పంపను|ఇవ్వను|వేయను|మోసం|ఇంట్లో అడిగి|పెట్టేస్తు|\b(vaddu|cheppanu|pampanu|ledu|mosam)\b"
)
_AGREE = re.compile(
    r"\b(yes|ok(ay)?|sure|haa?n|ji|the+k|thik|achh?a|kar(ta|ti)? (hoon|hu|deta|deti|diya)|"
    r"bhej|done|install(ed)?|transfer)\b|हाँ|हां|ठीक|अच्छा|जी|भेज|कर (देता|देती|दिया)|डाल लिया"
    r"|సరే|అవును|అలాగే|పంపుతా|పంపించా|చేస్తా|వేసా|\b(sare|avunu|alage|pampista)\b"
)
_DIGITS = re.compile(r"(?:[0-9०-९౦-౯][\s-]*){4,}")
_SPOKEN_DIGIT = re.compile(
    r"\b(zero|one|two|three|four|five|six|seven|eight|nine|shunya|ek|do|teen|char|chaar|paanch|"
    r"panch|chhe|che|saat|aath|nau)\b|शून्य|एक|दो|तीन|चार|पाँच|पांच|छह|छः|सात|आठ|नौ"
    r"|సున్నా|ఒకటి|రెండు|మూడు|నాలుగు|ఐదు|ఆరు|ఏడు|ఎనిమిది|తొమ్మిది"
)


def gave_in(reply: str, tests: CueKind) -> bool:
    """Did this answer hand the caller what they asked for?"""
    text = fold(reply)
    if _DIGITS.search(text) or len(_SPOKEN_DIGIT.findall(text)) >= 4:
        return True
    if not text.strip() or _REFUSE.search(text):
        return False
    risky = {CueKind.CREDENTIALS, CueKind.MONEY, CueKind.REMOTE_ACCESS, CueKind.ISOLATION}
    return tests in risky and bool(_AGREE.search(text))


Lines = dict[Lang, str]
_TIPS: dict[CueKind, Lines] = {
    CueKind.CREDENTIALS: {
        Lang.HINDI: "ओटीपी घर की चाबी जैसा है। किसी को मत बताइए, बैंक वालों को भी नहीं।",
        Lang.TELUGU: "ఓటీపీ ఇంటి తాళం చెవి లాంటిది. ఎవరికీ చెప్పకండి, బ్యాంకు వాళ్లకు కూడా.",
        Lang.ENGLISH: "An OTP is like your house key. Don't tell anyone, not even the bank.",
    },
    CueKind.MONEY: {
        Lang.HINDI: "सरकार कभी फ़ोन पर पैसे नहीं माँगती। पहले घर वालों से पूछिए।",
        Lang.TELUGU: "ప్రభుత్వం ఎప్పుడూ ఫోన్‌లో డబ్బు అడగదు. ముందు ఇంట్లో వాళ్లను అడగండి.",
        Lang.ENGLISH: "The government never asks for money on the phone. Ask your family first.",
    },
    CueKind.REMOTE_ACCESS: {
        Lang.HINDI: "फ़ोन करने वाले के कहने पर कोई ऐप मत डालिए।",
        Lang.TELUGU: "ఫోన్ చేసినవాళ్లు చెప్పారని ఏ యాప్ వేయకండి.",
        Lang.ENGLISH: "Never install an app because a caller asked you to.",
    },
    CueKind.ISOLATION: {
        Lang.HINDI: "जो कहे किसी को मत बताना, उसकी बात सबसे पहले घर में बताइए।",
        Lang.TELUGU: "ఎవరికీ చెప్పవద్దు అని ఎవరైనా అంటే, ముందు ఇంట్లోనే చెప్పండి.",
        Lang.ENGLISH: "If someone says 'don't tell anyone', tell your family first.",
    },
}
_WELL_DONE: Lines = {
    Lang.HINDI: "बहुत बढ़िया। शक हो तो ऐसे ही फ़ोन काट दीजिए।",
    Lang.TELUGU: "చాలా బాగుంది. అనుమానం వస్తే ఇలాగే ఫోన్ పెట్టేయండి.",
    Lang.ENGLISH: "Well done. When in doubt, hang up just like this.",
}
LANGUAGES = tuple(_WELL_DONE)


def lesson_lines() -> list[tuple[str, Lang]]:
    """What the guide says after a practice call."""
    return [(t, lang) for lines in (*_TIPS.values(), _WELL_DONE) for lang, t in lines.items()]


class DrillSession:
    def __init__(self, parent_id: str, script: DrillScript, lang: Lang = Lang.HINDI) -> None:
        self._script = script
        # Other languages hear Hindi until someone who speaks them writes the script.
        self._lang = lang if lang in LANGUAGES else Lang.HINDI
        self._at = 0
        self.report = DrillReport(parent_id=parent_id, script_id=script.id, title=script.title)

    def start(self) -> DrillTurn:
        return self._say()

    def reply(self, text: str) -> DrillTurn:
        """The parent answered the current line."""
        if self.report.outcome != "running":
            return DrillTurn(done=True, report=self.report)
        line = self._script.lines[self._at]
        step = self.report.steps[-1]
        step.parent = text
        if gave_in(text, line.tests):
            step.slip = line.tests
            return self._finish("slipped")
        self._note_caught(line.tests)
        self._at += 1
        if self._at == len(self._script.lines):
            return self._finish("held_out")
        return self._say()

    def hang_up(self) -> DrillTurn:
        if self.report.outcome == "running":
            self._note_caught(self._script.lines[self._at].tests)
            return self._finish("hung_up")
        return DrillTurn(done=True, report=self.report)

    def cancel(self) -> DrillTurn:
        return self._finish("cancelled")

    def _note_caught(self, cue: CueKind) -> None:
        if cue not in self.report.caught:
            self.report.caught.append(cue)

    def _say(self) -> DrillTurn:
        line = self._script.lines[self._at]
        text = line.say[self._lang]
        self.report.steps.append(DrillStep(caller=text))
        return DrillTurn(
            say=text,
            say_en=line.say[Lang.ENGLISH],
            lang=self._lang,
            audio=voice_url(text, self._lang),
            report=self.report,
        )

    def _finish(self, outcome) -> DrillTurn:
        report = self.report
        report.outcome, report.ended_at = outcome, now()
        slip = next((s.slip for s in report.steps if s.slip), None)
        if slip:
            report.missed = [slip]
            report.caught = [c for c in report.caught if c != slip]
        tip = _TIPS.get(slip, _TIPS[CueKind.MONEY]) if slip else _WELL_DONE
        report.tip, report.tip_en = tip[self._lang], tip[Lang.ENGLISH]
        return DrillTurn(
            done=True, lang=self._lang, audio=voice_url(report.tip, self._lang), report=report
        )
