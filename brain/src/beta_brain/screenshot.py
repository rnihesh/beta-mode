"""Reads the words in a screenshot with Tesseract, which is free and runs on our own machine.

Amazon Textract is the usual choice on AWS but doesn't read Hindi or any other Indian language.
Language files: brain/scripts/get_ocr_languages.py, or the tesseract-ocr-* packages in Docker.
"""

import asyncio
import os
import shutil
from pathlib import Path

from beta_contracts import Lang

FORMATS = {"image/png", "image/jpeg", "image/webp"}
FOLDER = Path(".cache/tessdata")
CODES = {
    Lang.HINDI: "hin", Lang.ENGLISH: "eng", Lang.TELUGU: "tel", Lang.TAMIL: "tam",
    Lang.KANNADA: "kan", Lang.MALAYALAM: "mal", Lang.MARATHI: "mar", Lang.GUJARATI: "guj",
    Lang.BENGALI: "ben", Lang.PUNJABI: "pan", Lang.ODIA: "ori",
}  # fmt: skip
SECONDS = 20


class ScreenReader:
    """Each extra language makes reading slower and less sure, so only likely ones are used."""

    def __init__(self) -> None:
        self._env = dict(os.environ, OMP_THREAD_LIMIT="1")
        if FOLDER.exists():
            self._env["TESSDATA_PREFIX"] = str(FOLDER.resolve())

    async def read(self, image: bytes, lang: Lang) -> str:
        codes = dict.fromkeys([CODES[lang], "eng", *(["hin"] if lang is Lang.ENGLISH else [])])
        process = await asyncio.create_subprocess_exec(
            "tesseract", "stdin", "stdout", "-l", "+".join(codes), "--psm", "6", "--dpi", "150",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
            env=self._env,
        )  # fmt: skip
        try:
            async with asyncio.timeout(SECONDS):
                text, _ = await process.communicate(image)
        except TimeoutError:
            process.kill()
            await process.wait()
            return ""
        lines = (line.strip() for line in text.decode(errors="ignore").splitlines())
        return "\n".join(line for line in lines if sum(c.isalnum() for c in line) > 1)


def make_screen_reader() -> ScreenReader | None:
    return ScreenReader() if shutil.which("tesseract") else None
