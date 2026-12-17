"""Fetch Tesseract's Indian language files into .cache/tessdata. Free, about 20 MB.

uv run python brain/scripts/get_ocr_languages.py
"""

import httpx
from beta_brain.screenshot import CODES, FOLDER

URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{}.traineddata"

FOLDER.mkdir(parents=True, exist_ok=True)
with httpx.Client(follow_redirects=True, timeout=120) as web:
    for code in CODES.values():
        target = FOLDER / f"{code}.traineddata"
        if not target.exists():
            reply = web.get(URL.format(code))
            reply.raise_for_status()
            target.write_bytes(reply.content)
            print(code, len(reply.content) // 1024, "KB")
