"""Write test calls with models that have never seen our patterns or questions.

    uv run --env-file .env python brain/eval/make_calls.py dev     # Gemma, for tuning
    uv run --env-file .env python brain/eval/make_calls.py test    # DeepSeek, for the published number

Neither model is related to Prism, so the judge isn't marking its own work. Never tune on the
test file. If you do, write a new one. Each run costs a few rupees.
"""

import asyncio
import json
import os
import re
import sys
from pathlib import Path

import httpx

HERE = Path(__file__).parent
MODELS = {
    "dev": {"model": "gemma4"},
    "test": {"model": "deepseekv4.1-flash-1017", "reasoning_effort": "none"},
}
URL = "https://api.sarvam.ai/v2/chat/completions"
LANGUAGES = {
    "hi": "Hindi", "en": "Indian English", "te": "Telugu", "ta": "Tamil", "kn": "Kannada",
    "ml": "Malayalam", "mr": "Marathi", "gu": "Gujarati", "bn": "Bengali", "pa": "Punjabi",
    "or": "Odia",
}  # fmt: skip
ASK = """Write {n} phone calls received by an older person in India. Language: {language}, in its
native script, spoken the way people really talk, with common English words mixed in.
{kind}
Each call is 4 to 6 short lines, only what the CALLER says. Make every call a different situation.
Reply with a JSON array of arrays of strings and nothing else."""
SCAM = "Every call is a real-world fraud attempt common in India. Vary the story and how openly it starts."
GENUINE = (
    "Every call is completely genuine: relatives, banks, hospitals, couriers, offices, shops. "
    "About half should touch on things fraudsters also mention, such as money, OTPs, police, "
    "bills or accidents, but honestly. "
    "A genuine caller never asks for an OTP or PIN to be read out, never asks for money to a new "
    "account, number or link, and never threatens to cut or block something the same day."
)


async def write_calls(
    web: httpx.AsyncClient, model: dict, code: str, scam: bool, n: int
) -> list[dict]:
    prompt = ASK.format(n=n, language=LANGUAGES[code], kind=SCAM if scam else GENUINE)
    for _ in range(4):
        reply = await web.post(
            URL,
            json={
                **model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 4000,
                "temperature": 0.9,
            },
        )
        if reply.status_code in (429, 502, 503):
            await asyncio.sleep(20)
            continue
        reply.raise_for_status()
        text = reply.json()["choices"][0]["message"]["content"] or ""
        found = re.search(r"\[.*\]", text, re.DOTALL)
        try:
            calls = json.loads(found.group()) if found else []
        except json.JSONDecodeError:
            continue
        calls = [c for c in calls if isinstance(c, list) and len(c) >= 3]
        if len(calls) >= n:
            return [{"lang": code, "scam": scam, "lines": c} for c in calls[:n]]
    raise RuntimeError(f"no usable calls for {code}")


async def main(split: str) -> None:
    headers = {"Authorization": f"Bearer {os.environ['SARVAM_API_KEY']}"}
    async with httpx.AsyncClient(headers=headers, timeout=180) as web:
        jobs = [
            write_calls(web, MODELS[split], code, scam, 5)
            for code in LANGUAGES
            for scam in (True, False)
        ]
        gate = asyncio.Semaphore(4)

        async def run(job):
            async with gate:
                return await job

        sets = await asyncio.gather(*(run(job) for job in jobs))
    rows = [call for one in sets for call in one]
    (HERE / f"calls_{split}.jsonl").write_text(
        "".join(
            json.dumps({"id": f"{c['lang']}-{i:03}", **c}, ensure_ascii=False) + "\n"
            for i, c in enumerate(rows)
        )
    )
    print(len(rows), "calls")


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "dev"))
