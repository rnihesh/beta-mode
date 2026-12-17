"""Fetch every advisory page and check that our quote is really on it."""

import html
import re
import shutil
import subprocess
import sys
import tempfile

import httpx
from beta_brain import all_advisories


def squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", text).lower()


def page_text(response: httpx.Response) -> str:
    if response.content[:4] == b"%PDF":
        if not shutil.which("pdftotext"):
            raise RuntimeError("pdftotext is needed to read PDF sources")
        with tempfile.NamedTemporaryFile(suffix=".pdf") as pdf:
            pdf.write(response.content)
            pdf.flush()
            run = subprocess.run(["pdftotext", pdf.name, "-"], capture_output=True, check=True)
            return run.stdout.decode()
    return html.unescape(re.sub(r"<[^>]+>", " ", response.text))


def main() -> int:
    missing, pages = 0, {}
    with httpx.Client(
        follow_redirects=True, timeout=40, headers={"User-Agent": "Mozilla/5.0"}
    ) as web:
        for advisory in all_advisories():
            try:
                if advisory.url not in pages:
                    pages[advisory.url] = squash(page_text(web.get(advisory.url)))
                found = squash(advisory.quote) in pages[advisory.url]
            except (httpx.HTTPError, RuntimeError) as error:
                print(f"ERROR    {advisory.id}: {error}")
                missing += 1
                continue
            print(f"{'ok      ' if found else 'MISSING '} {advisory.id}")
            missing += not found
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
