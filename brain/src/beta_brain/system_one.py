"""Asks one yes/no question per scam cue about the newest line of a call.

Patterns only know the words they were given. A System One model understands the sentence,
answers every question at once with a probability, and is fast enough to run on each line.
Two services speak the same format: Sarvam Prism, built for Indian languages, and Jev.
Text goes to that service, so this is off unless FAST_READER is set.
"""

from dataclasses import dataclass, field
from typing import Literal, Protocol

import httpx
from beta_contracts import CueKind as C
from beta_contracts import RedFlag

SERVICES = {
    "prism": ("https://api.sarvam.ai/v2/systemone", "sarvam-prism"),
    "jev": ("https://api.typesafe.ai/v1/systemone", "jev-latest"),
}
SURE = 0.8

_ASK: dict[C, tuple[str, str]] = {
    C.AUTHORITY: (
        "claims to be police, CBI, customs, a court, a regulator or another government officer",
        "only mentions such people, for example in news or gossip",
    ),
    C.ACCUSATION: (
        "tells the listener there is a case, complaint or illegal activity in the listener's name",
        "talks about someone else's case",
    ),
    C.ARREST_THREAT: (
        "threatens the listener with arrest, a warrant or jail",
        "talks about an arrest that doesn't threaten the listener",
    ),
    C.ISOLATION: (
        "tells the listener to keep this secret from family, or not to end the call",
        "asks to keep a surprise, or simply to wait a moment",
    ),
    C.CREDENTIALS: (
        "asks the listener to give an OTP, PIN, CVV, password or card number",
        "advises never to share them, or mentions showing an OTP to a delivery person",
    ),
    C.REMOTE_ACCESS: (
        "asks the listener to install an app, open a file or share their screen",
        "mentions an app without asking for that",
    ),
    C.OPEN_LINK: (
        "tells the listener to use a link, QR code or phone number that the speaker provides",
        "says to use the official app, visit the office, or call a family member back",
    ),
    C.MONEY: (
        "pushes the listener to send money, pay a fee or move savings",
        "mentions ordinary payments between family, shops or a society office",
    ),
    C.ACCOUNT_BLOCK: (
        "warns that the listener's bank account, card or KYC will be blocked or has expired",
        "gives routine account information",
    ),
    C.SIM_BLOCK: (
        "warns that the listener's phone number or SIM will be disconnected",
        "talks about a recharge or plan",
    ),
    C.UTILITY_CUT: (
        "threatens to cut the listener's electricity, gas or water unless they act",
        "announces planned maintenance",
    ),
    C.PARCEL: (
        "says a parcel in the listener's name is seized, illegal or stuck at customs",
        "is an ordinary delivery",
    ),
    C.PRIZE_OR_JOB: (
        "offers a prize, refund, reward points, easy earnings or a loan that needs a step first",
        "talks about a real job or purchase",
    ),
    C.FAMILY_EMERGENCY: (
        "says a relative is in trouble and needs money now, or claims to be that relative",
        "shares family news without asking for money",
    ),
}


Speaker = Literal["caller", "parent"]


@dataclass
class Reading:
    flags: list[RedFlag] = field(default_factory=list)
    speaker: Speaker | None = None


class CueReader(Protocol):
    async def read(self, line: str, earlier: str, seq: int | None) -> Reading: ...


def build_questions() -> dict[str, dict]:
    questions: dict[str, dict] = {
        cue.value: {
            "type": "noul",
            "instructions": f"In `line`, does the speaker do this: {yes}?",
            "criteria": {"true": f"The speaker {yes}", "false": f"The speaker {no}, or neither"},
        }
        for cue, (yes, no) in _ASK.items()
    }
    questions["speaker"] = {
        "type": "choice",
        "instructions": "This is a phone call to an older person. Who says `line`?",
        "criteria": {
            "caller": "The person who rang: introduces themselves, explains, asks, instructs or warns",
            "parent": "The older person who picked up: answers, agrees, refuses, asks who is calling, "
            "or reads something out because they were asked to",
        },
    }
    return questions


class SystemOneReader:
    def __init__(self, key: str, service: str = "prism", http: httpx.AsyncClient | None = None):
        self._url, self._model = SERVICES[service]
        self._http = http or httpx.AsyncClient(timeout=4)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._questions = build_questions()
        self.tokens = 0

    async def read(self, line: str, earlier: str, seq: int | None) -> Reading:
        reply = await self._http.post(
            self._url,
            headers=self._headers,
            json={
                "model": self._model,
                "state": {
                    "about": "Phone call or message received by an older person in India. "
                    "May be in any Indian language, with speech recognition mistakes.",
                    "earlier": earlier[-1500:],
                    "line": line,
                },
                "questions": self._questions,
            },
        )
        reply.raise_for_status()
        body = reply.json()
        self.tokens += body.get("usage", {}).get("input_tokens", 0)
        answers = body["answers"]
        who = answers.pop("speaker", None)
        return Reading(
            flags=[
                RedFlag(cue=C(name), quote=line, segment_seq=seq)
                for name, answer in answers.items()
                if answer["noul"] >= SURE
            ],
            speaker=who["choice"] if who and who["probabilities"][who["choice"]] >= 0.65 else None,
        )


def make_reader(name: str, keys: dict[str, str]) -> CueReader | None:
    if name in ("", "none"):
        return None
    if name in SERVICES and keys.get(name):
        return SystemOneReader(keys[name], name)
    raise ValueError("FAST_READER must be none, prism (SARVAM_API_KEY) or jev (TYPESAFE_API_KEY)")
