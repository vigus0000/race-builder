"""Write shared/contract.schema.json: python -m app.schemas.export"""

import json
from pathlib import Path

from pydantic import TypeAdapter

from app.schemas import CarSpec, SimResult, Track

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "shared" / "contract.schema.json"


def render_schema() -> str:
    schema = {
        "CarSpec": CarSpec.model_json_schema(),
        "Track": Track.model_json_schema(),
        "SimResult": TypeAdapter(SimResult).json_schema(),
    }
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    SCHEMA_PATH.write_text(render_schema(), encoding="utf-8", newline="\n")
    print(f"wrote {SCHEMA_PATH}")
