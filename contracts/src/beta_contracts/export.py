"""Write contracts/schema.json. The web types are generated from that file."""

import json
from pathlib import Path

from .models import Contract

PATH = Path(__file__).resolve().parents[2] / "schema.json"


def render() -> str:
    schema = Contract.model_json_schema(mode="serialization")
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    PATH.write_text(render())
    print(f"wrote {PATH}")
