"""Measure detection against two baselines.

    uv run python brain/eval/benchmark.py                 # rules and keyword baseline, free
    uv run --env-file .env python brain/eval/benchmark.py --reader prism   # about Rs 3
    uv run --env-file .env python brain/eval/benchmark.py --agent openai   # GPT-6 Luna

Messages: Ridham115/indian-scam-sms-synthetic-audited (CC BY 4.0), Hindi, English and Hinglish
rows. Patterns were tuned and the wording model trained on the dev split only; the published numbers use the test split.
Calls: calls_test.jsonl, 110 calls in 11 languages written by DeepSeek (see make_calls.py), and
calls.jsonl, 24 harder look-alikes written by the team. Everything is written, not recorded.
"""

import argparse
import asyncio
import csv
import hashlib
import json
import os
import statistics
import urllib.request
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx
from beta_brain import CallAssessor, CueReader, check_message, make_judge, make_reader
from beta_brain.agent import Judge
from beta_brain.cues import find_cues, score_message
from beta_brain.kinds import DANGER_AT
from beta_brain.system_one import SystemOneReader
from beta_contracts import TranscriptSegment

HERE = Path(__file__).parent
DATA = HERE / ".data" / "messages.csv"
RESULTS = HERE / "results.json"
REVISION = "main"
URL = (
    "https://huggingface.co/datasets/Ridham115/indian-scam-sms-synthetic-audited"
    f"/resolve/{REVISION}/data/synthetic_audited.csv"
)
LANGUAGES = {"hi", "en", "hinglish"}

# The list most spam filters and advice articles start from.
KEYWORDS = [
    "otp", "kyc", "lottery", "prize", "winner", "urgent", "blocked", "suspended", "verify", "cbi",
    "police", "arrest", "refund", "click", "anydesk", "customs", "ओटीपी", "केवाईसी", "लॉटरी",
    "इनाम", "पुलिस", "गिरफ्तार", "तुरंत",
]  # fmt: skip

Classifier = Callable[[str], Awaitable[bool]]


def load_messages(split: str) -> list[tuple[str, bool]]:
    if not DATA.exists():
        DATA.parent.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL, DATA)
    rows = []
    with DATA.open() as file:
        for row in csv.DictReader(file):
            if row["language"] not in LANGUAGES:
                continue
            bucket = int(hashlib.sha256(row["row_id"].encode()).hexdigest(), 16) % 10
            if ("dev" if bucket < 4 else "test") == split:
                rows.append((row["text"], row["label"] == "scam"))
    return rows


def load_calls(name: str = "calls") -> list[dict]:
    return [json.loads(line) for line in (HERE / f"{name}.jsonl").read_text().splitlines()]


def rates(pairs: list[tuple[bool, bool]]) -> dict:
    """pairs of (predicted, actual)"""
    hit = sum(p and a for p, a in pairs)
    false = sum(p and not a for p, a in pairs)
    scams = sum(a for _, a in pairs)
    return {
        "n": len(pairs),
        "recall": round(hit / scams, 3),
        "false_positive_rate": round(false / (len(pairs) - scams), 3),
        "precision": round(hit / (hit + false), 3) if hit + false else None,
    }


async def keyword(text: str) -> bool:
    return any(word in text.lower() for word in KEYWORDS)


async def patterns(text: str) -> bool:
    return score_message(find_cues(text)) >= DANGER_AT


def ours(judge: Judge | None = None) -> Classifier:
    async def run(text: str) -> bool:
        return (await check_message(text, judge)).level == "danger"

    return run


class PatientReader:
    """Waits out rate limits, and counts lines it never got an answer for."""

    def __init__(self, reader: SystemOneReader) -> None:
        self.inner, self.unanswered = reader, 0
        self._gate = asyncio.Semaphore(3)

    async def read(self, line: str, earlier: str, seq: int | None):
        async with self._gate:
            for wait in (2, 5, 15, 30, 60, 60):
                try:
                    return await self.inner.read(line, earlier, seq)
                except httpx.HTTPStatusError as error:
                    if error.response.status_code not in (429, 502, 503):
                        raise
                except httpx.TransportError:
                    pass
                await asyncio.sleep(wait)
        self.unanswered += 1
        raise RuntimeError("no answer")


async def score_messages(system: Classifier, rows: list[tuple[str, bool]]) -> dict:
    gate = asyncio.Semaphore(8)

    async def one(text: str, scam: bool) -> tuple[bool, bool]:
        async with gate:
            return await system(text), scam

    return rates(await asyncio.gather(*(one(*row) for row in rows)))


async def warned_at(lines: list[str], judge: Judge | None, reader: CueReader | None) -> int | None:
    """Index of the line after which Beta Mode would have warned."""
    assessor = CallAssessor(judge, reader)
    for seq, text in enumerate(lines):
        segment = TranscriptSegment(seq=seq, text=text)
        verdict = assessor.hear(segment)
        if verdict.level != "danger":
            verdict = await assessor.read(segment) or verdict
        if verdict.level != "danger" and assessor.wants_agent():
            verdict = await assessor.think() or verdict
        if verdict.level == "danger":
            return seq
    return None


async def score_calls(
    calls: list[dict], judge: Judge | None = None, reader: CueReader | None = None
) -> dict:
    gate = asyncio.Semaphore(6)

    async def one(call: dict) -> int | None:
        async with gate:
            return await warned_at(call["lines"], judge, reader)

    stops = await asyncio.gather(*(one(c) for c in calls))
    result = rates([(s is not None, c["scam"]) for s, c in zip(stops, calls, strict=True)])
    lines = [s + 1 for s, c in zip(stops, calls, strict=True) if s is not None and c["scam"]]
    result["median_lines_heard_before_warning"] = statistics.median(lines) if lines else None
    result["wrong"] = [
        c["id"] for s, c in zip(stops, calls, strict=True) if (s is not None) != c["scam"]
    ]
    return result


async def keyword_calls(calls: list[dict]) -> dict:
    return rates([(await keyword(" ".join(c["lines"])), c["scam"]) for c in calls])


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--agent", choices=["openai", "anthropic", "bedrock"], help="also run the agent"
    )
    parser.add_argument("--reader", choices=["prism", "jev"], help="also run a fast reader")
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--show-errors", action="store_true")
    args = parser.parse_args()

    rows, calls = load_messages(args.split)[: args.limit], load_calls(f"calls_{args.split}")
    ours_calls = load_calls()
    out = {
        "split": args.split,
        "messages": {
            "keyword list": await score_messages(keyword, rows),
            "beta mode, patterns only": await score_messages(patterns, rows),
            "beta mode, offline": await score_messages(ours(), rows),
        },
        "calls": {
            "keyword list": await keyword_calls(calls),
            "beta mode, offline": await score_calls(calls),
        },
        "team_calls": {
            "keyword list": await keyword_calls(ours_calls),
            "beta mode, offline": await score_calls(ours_calls),
        },
    }
    if args.reader:
        keys = {"prism": "SARVAM_API_KEY", "jev": "TYPESAFE_API_KEY"}
        reader = PatientReader(
            make_reader(args.reader, {k: os.environ.get(v, "") for k, v in keys.items()})
        )
        name = f"beta mode with {args.reader}"
        out["calls"][name] = await score_calls(calls, reader=reader)
        out["team_calls"][name] = await score_calls(ours_calls, reader=reader)
        print(f"{reader.inner.tokens} tokens sent, {reader.unanswered} lines unanswered")
        if reader.unanswered:
            raise SystemExit("Some lines got no answer, so these numbers would be wrong.")
    if args.agent:
        keys = {n: os.environ.get(f"{n.upper()}_API_KEY", "") for n in ("openai", "anthropic")}
        region = os.environ.get("AWS_REGION", "ap-south-1")
        judge = make_judge(args.agent, region=region, keys=keys)
        name = f"beta mode with {args.agent}"
        out["messages"][name] = await score_messages(ours(judge), rows)
        out["calls"][name] = await score_calls(calls, judge)
        out["team_calls"][name] = await score_calls(ours_calls, judge)

    if args.show_errors:
        for text, scam in rows:
            verdict = await check_message(text)
            if (verdict.level == "danger") != scam:
                print(
                    "MISS " if scam else "FALSE",
                    verdict.risk,
                    [f.cue.value for f in verdict.flags],
                    text,
                )
    print(json.dumps(out, indent=2))
    if args.split == "test" and not args.limit:
        RESULTS.write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
