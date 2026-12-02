"""OpenAPI document, including contract models that no endpoint uses yet."""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import TypeAdapter

from app.schemas import SimResult, Track

_REF = "#/components/schemas/{model}"


def install_openapi(app: FastAPI) -> None:
    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            document = get_openapi(
                title=app.title,
                version=app.version,
                routes=app.routes,
                separate_input_output_schemas=False,
            )
            components = document.setdefault("components", {}).setdefault(
                "schemas", {}
            )
            for name, model in (("Track", Track), ("SimResult", SimResult)):
                schema = TypeAdapter(model).json_schema(ref_template=_REF)
                for child, definition in schema.pop("$defs", {}).items():
                    components.setdefault(child, definition)
                components[name] = schema
            app.openapi_schema = document
        return app.openapi_schema

    app.openapi = openapi
