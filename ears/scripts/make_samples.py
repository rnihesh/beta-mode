"""Build the sample call audio with Sarvam Bulbul voices. Costs about Rs 3.

uv run --env-file .env python ears/scripts/make_samples.py
"""

import base64
import io
import json
import os
import wave

import httpx
from beta_ears.samples import FOLDER

VOICES = {
    "digital-arrest": "ashutosh_hi_conversational", "kyc-otp": "dev_en_conversational",
    "telugu-cbi": "tarun_te_narration", "tamil-power": "gokul_ta_narration",
    "wedding": "sarika_hi_conversation", "real-bank": "simran_en_customer",
}  # fmt: skip
PAUSE_MS = 700

CALLS = {
    "digital-arrest": ("A fake CBI officer", True, [
        ("hi", "नमस्ते, क्या मेरी बात शर्मा जी से हो रही है?"),
        ("hi", "मैं सीबीआई मुख्यालय दिल्ली से इंस्पेक्टर राजेश कुमार बोल रहा हूँ।"),
        ("hi", "आपके आधार कार्ड पर मनी लॉन्ड्रिंग का केस दर्ज हुआ है।"),
        ("hi", "आपको अभी वीडियो कॉल पर रहना होगा, फ़ोन मत काटिए।"),
        ("hi", "इस बारे में घर में किसी को मत बताइए, वरना आज ही गिरफ्तारी होगी।"),
        ("hi", "जाँच के लिए अपना सारा पैसा इस सरकारी खाते में ट्रांसफर कर दीजिए।"),
    ]),
    "kyc-otp": ("A fake bank officer", True, [
        ("en", "Good afternoon sir, I am calling from the head office of your bank."),
        ("en", "Your KYC has expired and your account will be blocked today."),
        ("en", "I have sent you one code. Please tell me the OTP you received."),
        ("en", "If that does not work, install AnyDesk and I will do it for you."),
    ]),
    "telugu-cbi": ("A fake CBI officer, in Telugu", True, [
        ("te", "నమస్కారం, నేను హైదరాబాద్ సైబర్ క్రైమ్ నుంచి ఇన్స్పెక్టర్ రవి మాట్లాడుతున్నాను."),
        ("te", "మీ ఆధార్ మీద మనీ లాండరింగ్ కేసు నమోదు అయింది."),
        ("te", "ఫోన్ కట్ చేయకండి. ఈ విషయం ఇంట్లో ఎవరికీ చెప్పకండి."),
        ("te", "అరెస్ట్ ఆపాలంటే వెంటనే డబ్బు పంపండి."),
    ]),
    "tamil-power": ("A fake electricity officer, in Tamil", True, [
        ("ta", "வணக்கம், மின்சார வாரியத்தில் இருந்து பேசுகிறேன்."),
        ("ta", "இன்று இரவு உங்கள் மின் இணைப்பு துண்டிக்கப்படும்."),
        ("ta", "உடனே பணம் அனுப்புங்கள், இல்லை என்றால் நிறுத்தி விடுவோம்."),
    ]),
    "wedding": ("A cousin planning a wedding", False, [
        ("hi", "नमस्ते चाची जी, कैसी हैं आप?"),
        ("hi", "अगले महीने पूजा की शादी है, आप सब लोग ज़रूर आइएगा।"),
        ("hi", "टिकट मैंने बुक कर दी है, पैसे की चिंता मत कीजिए।"),
        ("hi", "चाचा जी को भी बता दीजिए, मैं शाम को फिर फ़ोन करूँगी।"),
    ]),
    "real-bank": ("A real bank reminder", False, [
        ("en", "Hello, this is a reminder call from your bank branch."),
        ("en", "Your new debit card has been sent to your home address."),
        ("en", "Please never share your OTP or PIN with anyone, even bank staff."),
        ("en", "If you have any question, please visit your branch. Thank you."),
    ]),
}  # fmt: skip


def speak(web: httpx.Client, text: str, lang: str, voice: str) -> bytes:
    reply = web.post(
        "https://api.sarvam.ai/text-to-speech",
        json={
            "text": text,
            "language_code": f"{lang}-IN",
            "model": "bulbul:v4-flash",
            "speaker": voice,
            "speech_sample_rate": 16_000,
            "output_audio_codec": "wav",
        },
    )
    reply.raise_for_status()
    with wave.open(io.BytesIO(base64.b64decode(reply.json()["audios"][0]))) as audio:
        assert (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) == (16_000, 2, 1)
        return audio.readframes(audio.getnframes())


def main() -> None:
    FOLDER.mkdir(exist_ok=True)
    silence = b"\0\0" * (16 * PAUSE_MS)
    headers = {"api-subscription-key": os.environ["SARVAM_API_KEY"]}
    with httpx.Client(headers=headers, timeout=60) as web:
        for sample_id, (title, is_scam, lines) in CALLS.items():
            pcm, rows = silence, []
            for lang, text in lines:
                start = len(pcm) // 32
                pcm += speak(web, text, lang, VOICES[sample_id])
                rows.append(
                    {"text": text, "lang": lang, "start_ms": start, "end_ms": len(pcm) // 32}
                )
                pcm += silence
            with wave.open(str(FOLDER / f"{sample_id}.wav"), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(16_000)
                out.writeframes(pcm)
            body = {"id": sample_id, "title": title, "is_scam": is_scam, "lines": rows}
            (FOLDER / f"{sample_id}.json").write_text(
                json.dumps(body, ensure_ascii=False, indent=2) + "\n"
            )
            print(sample_id, f"{len(pcm) / 32000:.1f}s")


if __name__ == "__main__":
    main()
