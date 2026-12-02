"""Rules shared by every contract model (docs/contract.md section 1)."""

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict


def _reject_bool(value: object) -> object:
    # True == 1, so Literal[1] alone would accept it.
    if isinstance(value, bool):
        raise ValueError("schema_version must be an integer")
    return value


SchemaVersion = Annotated[Literal[1], BeforeValidator(_reject_bool)]


class ContractModel(BaseModel):
    # strict: no string-to-number or bool-to-number conversion. Integers are
    # still accepted for float fields.
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
