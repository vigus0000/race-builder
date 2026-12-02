"""Generate frontend/src/api/types.ts from the OpenAPI document: make gen-types"""

import json
import re
from pathlib import Path

from app.main import create_app

TYPES_PATH = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "api" / "types.ts"
)
_HEADER = "// Generated from the backend OpenAPI document by `make gen-types`.\n// Do not edit.\n"
_PRIMITIVES = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "null": "null",
}
_IDENTIFIER = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")


def _union(types: list[str]) -> str:
    return " | ".join(dict.fromkeys(types))


def _type(schema: dict) -> str:
    """The TypeScript type of one JSON schema node."""
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "const" in schema:
        return json.dumps(schema["const"], ensure_ascii=False)
    if "enum" in schema:
        return _union([json.dumps(v, ensure_ascii=False) for v in schema["enum"]])
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return _union([_type(option) for option in schema[key]])
    kind = schema.get("type")
    if kind in _PRIMITIVES:
        return _PRIMITIVES[kind]
    if kind == "array":
        item = _type(schema["items"])
        return f"({item})[]" if " | " in item else f"{item}[]"
    # Fail loudly rather than emit a wrong type; extend when a model needs more.
    raise ValueError(f"unsupported JSON schema: {schema}")


def _fields(schema: dict) -> list[str]:
    required = set(schema.get("required", []))
    fields = []
    for name, value in schema["properties"].items():
        key = name if _IDENTIFIER.fullmatch(name) else json.dumps(name)
        optional = "" if name in required else "?"
        fields.append(f"{key}{optional}: {_type(value)}")
    return fields


def _declaration(name: str, schema: dict) -> str:
    if schema.get("type") == "object" and "properties" in schema:
        body = "".join(f"  {field};\n" for field in _fields(schema))
        return f"export interface {name} {{\n{body}}}\n"
    return f"export type {name} = {_type(schema)};\n"


def render_types() -> str:
    components = create_app().openapi()["components"]["schemas"]
    declarations = [_declaration(name, components[name]) for name in sorted(components)]
    return "\n".join([_HEADER, *declarations])


if __name__ == "__main__":
    TYPES_PATH.parent.mkdir(parents=True, exist_ok=True)
    TYPES_PATH.write_text(render_types(), encoding="utf-8", newline="\n")
    print(f"wrote {TYPES_PATH}")
