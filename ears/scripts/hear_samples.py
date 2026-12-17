"""Run a speech engine on the sample audio and show what Beta Mode would do.

uv run --extra local python ears/scripts/hear_samples.py            # offline Whisper
uv run python ears/scripts/hear_samples.py transcribe               # Amazon Transcribe, paid
"""

import asyncio
import os
import sys

from beta_brain import CallAssessor
from beta_contracts import Lang
from beta_ears import call_languages, list_samples, make_transcriber, pace


async def main() -> None:
    engine = sys.argv[1] if len(sys.argv) > 1 else "whisper"
    region = os.environ.get("AWS_REGION", "ap-south-1")
    for sample in list_samples():
        print(f"\n{sample.id} ({'scam' if sample.is_scam else 'ordinary'})")
        assessor, speed = CallAssessor(), 1 if engine == "transcribe" else 0
        home = next((x.lang for x in sample.lines if x.lang is not Lang.ENGLISH), Lang.HINDI)
        ears = make_transcriber(
            engine,
            region=region,
            languages=call_languages(home),
            sarvam_key=os.environ.get("SARVAM_API_KEY", ""),
        )
        async for segment in ears.stream(pace(sample.pcm(), speed=speed)):
            verdict = assessor.hear(segment)
            if segment.is_final:
                print(
                    f"  {segment.end_ms / 1000:5.1f}s {verdict.level:6} {verdict.risk:3} {segment.text}"
                )


asyncio.run(main())
