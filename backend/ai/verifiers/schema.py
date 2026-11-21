"""schema_valid (spec 02 AIS-07): a reply must parse into the prompt's own schema.

The check uses the full schema from the prompt folder. The schema sent to the API is a reduced copy
(the API refuses some keywords), so this is the check that holds the model to every rule, including
the ones the API does not enforce. A reply that does not parse is a failed unit set, never repaired.

A reason names the position and the rule, never the value, so a reply cannot put its own text into
a message.
"""

import json
from collections.abc import Mapping
from typing import Final

from jsonschema import Draft7Validator
from jsonschema.exceptions import ValidationError
from pydantic import JsonValue

from ai.verifiers.findings import Finding

MAX_FINDINGS: Final = 20

_RULES: Final = {
    "type": "has the wrong type",
    "enum": "is not one of the allowed values",
    "const": "is not the one allowed value",
    "pattern": "does not match the required form",
    "minLength": "is shorter than the schema allows",
    "maxLength": "is longer than the schema allows",
    "minItems": "has fewer items than the schema requires",
    "maxItems": "has more items than the schema allows",
    "minimum": "is below the minimum",
    "maximum": "is above the maximum",
    "additionalProperties": "has a field the schema does not allow",
    "required": "is missing a required field",
}


def _path(error: ValidationError) -> str:
    text = "$"
    for step in error.absolute_path:
        text += f"[{step}]" if isinstance(step, int) else f".{step}"
    return text


def parse_reply(text: str) -> tuple[JsonValue, None] | tuple[None, Finding]:
    """The reply text as JSON, or a finding saying it is not JSON. No repair is attempted: no
    fences are stripped and no text around the object is cut away."""
    try:
        value: JsonValue = json.loads(text, parse_constant=_refuse_constant)
    except ValueError, RecursionError:
        return None, Finding("schema_valid", "the reply is not valid JSON")
    return value, None


def _refuse_constant(name: str) -> object:
    """NaN, Infinity and -Infinity are not JSON. Python reads them anyway, and a stored result
    cannot hold them, so they are refused here as the reply not being valid JSON."""
    raise ValueError(f"{name} is not valid JSON")


def schema_valid(instance: object, schema: Mapping[str, object]) -> list[Finding]:
    """The reply satisfies every rule of the prompt's schema."""
    validator = Draft7Validator(dict(schema))
    errors = sorted(
        validator.iter_errors(instance), key=lambda error: (_path(error), error.validator)
    )
    found = [
        Finding(
            "schema_valid",
            _RULES.get(str(error.validator), f"does not satisfy the schema rule {error.validator}"),
            _path(error),
        )
        for error in errors[:MAX_FINDINGS]
    ]
    if len(errors) > MAX_FINDINGS:
        found.append(
            Finding("schema_valid", f"and {len(errors) - MAX_FINDINGS} more schema problems")
        )
    return found
