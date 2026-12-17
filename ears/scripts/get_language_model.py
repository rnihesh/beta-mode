"""Fetch an offline speech model trained for one language. About 1 GB to download, 240 MB kept.

    uv run --extra local --with transformers --with torch \\
        python ears/scripts/get_language_model.py te
"""

import subprocess
import sys

from beta_ears.local_whisper import FOLDER

MODELS = {"te": "vasista22/whisper-telugu-small"}  # Apache 2.0


def main() -> int:
    lang = sys.argv[1] if len(sys.argv) > 1 else ""
    if lang not in MODELS:
        print(f"Choose one of: {', '.join(MODELS)}")
        return 1
    target = FOLDER / lang
    command = ["ct2-transformers-converter", "--model", MODELS[lang], "--output_dir", str(target)]
    return subprocess.run([*command, "--quantization", "int8"]).returncode


if __name__ == "__main__":
    sys.exit(main())
