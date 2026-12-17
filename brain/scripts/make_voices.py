"""Record every fixed line with Sarvam Bulbul. Only missing files are made, so reruns are free.

SARVAM_API_KEY=... uv run python brain/scripts/make_voices.py          # everything
SARVAM_API_KEY=... uv run python brain/scripts/make_voices.py --lang te
uv run python brain/scripts/make_voices.py --count                      # cost estimate only
"""

import argparse
import base64
import os
import sys
import time

import httpx
from beta_brain.drills import lesson_lines, list_scripts
from beta_brain.voices import FOLDER, voice_file
from beta_brain.warnings import all_warnings

URL = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v4-flash"
RUPEES_PER_CHARACTER = 2 / 1000  # before tax

# The voice that warns and teaches: warm and unhurried.
GUIDE = {
    "hi": "ritu_hi_customer_warm", "en": "shalini_en_companion", "te": "kavitha_te_conversation",
    "ta": "vijay_ta_narration", "kn": "chaitra_kn_conversation", "ml": "ritu_hi_customer_warm",
    "mr": "ishita_mr_conversational", "gu": "pooja_gu_conversational",
    "bn": "roopa_bn_conversational", "pa": "harpreet_pa_narration", "or": "ritu_hi_customer_warm",
}  # fmt: skip
# The pretend scammer in practice calls is always someone else.
CALLER = {
    "hi": "ashutosh_hi_conversational",
    "en": "dev_en_conversational",
    "te": "tarun_te_narration",
}
CALLER_WOMAN = {
    "hi": "sarika_hi_conversation",
    "en": "simran_en_conversation",
    "te": "pooja_te_conversation",
}
WOMEN = {"bank-otp"}
# These two speak slowly by nature, and a slow warning is a late warning.
PACE = {"shalini_en_companion": 1.2, "kavitha_te_conversation": 1.12}


def cast() -> dict[tuple[str, str], str]:
    """Every (text, language) we can say, with the voice that says it."""
    lines = {(w.text, w.lang): GUIDE[w.lang] for w in all_warnings()}
    lines |= {(text, lang): GUIDE[lang] for text, lang in lesson_lines()}
    for script in list_scripts():
        voices = CALLER_WOMAN if script.id in WOMEN else CALLER
        lines |= {(t, lang): voices[lang] for line in script.lines for lang, t in line.say.items()}
    return lines


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang")
    parser.add_argument("--count", action="store_true")
    args = parser.parse_args()

    todo = [
        (text, lang, voice)
        for (text, lang), voice in cast().items()
        if args.lang in (None, lang) and not voice_file(text, lang).exists()
    ]
    size = sum(len(text) for text, _, _ in todo)
    print(f"{len(todo)} lines, {size} characters, about Rs {size * RUPEES_PER_CHARACTER:.0f}")
    if args.count or not todo:
        return 0
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        print("Set SARVAM_API_KEY first.")
        return 1

    FOLDER.mkdir(exist_ok=True)
    with httpx.Client(headers={"api-subscription-key": key}, timeout=60) as web:
        for text, lang, voice in todo:
            reply = web.post(
                URL,
                json={
                    "text": text,
                    "language_code": "od-IN" if lang == "or" else f"{lang}-IN",
                    "model": MODEL,
                    "speaker": voice,
                    "pace": PACE.get(voice, 0.95),
                    "output_audio_codec": "mp3",
                },
            )
            if reply.status_code == 429:
                time.sleep(20)
                print("Too fast for the plan. Run again to continue.")
                return 1
            if reply.is_error:
                print(f"{lang}: {reply.status_code} {reply.text[:200]}")
                return 1
            voice_file(text, lang).write_bytes(base64.b64decode(reply.json()["audios"][0]))
            print(f"{lang} {text[:50]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
