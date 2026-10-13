"""Field specs: what to pull out of a document, described as data.

A spec is a small JSON file, so the same tool works on datasheets, filings,
papers, contracts or anything else without code changes:

    {
      "name": "product_datasheet",
      "description": "Key electrical limits from a component datasheet.",
      "fields": [
        {"name": "supply_voltage_max_v", "type": "number",
         "description": "Maximum supply voltage in volts."}
      ]
    }
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

TYPES = {"string", "number", "integer", "boolean"}
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


@dataclass(frozen=True)
class Field:
    name: str
    type: str
    description: str


@dataclass(frozen=True)
class Spec:
    name: str
    description: str
    fields: tuple[Field, ...]


class SpecError(ValueError):
    pass


def load_spec(path: str | Path) -> Spec:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return parse_spec(raw)


def parse_spec(raw: dict) -> Spec:
    if not isinstance(raw, dict):
        raise SpecError("spec must be a JSON object")
    fields_raw = raw.get("fields")
    if not isinstance(fields_raw, list) or not fields_raw:
        raise SpecError("spec needs a non-empty 'fields' list")
    seen: set[str] = set()
    fields = []
    for f in fields_raw:
        name, ftype, desc = f.get("name"), f.get("type"), f.get("description", "")
        if not isinstance(name, str) or not NAME_RE.match(name):
            raise SpecError(f"bad field name {name!r}: use lowercase letters, digits and underscores")
        if name in seen:
            raise SpecError(f"duplicate field name {name!r}")
        if ftype not in TYPES:
            raise SpecError(f"field {name!r}: type must be one of {sorted(TYPES)}")
        if not isinstance(desc, str) or not desc.strip():
            raise SpecError(f"field {name!r}: add a description; it is the model's only instruction for this field")
        seen.add(name)
        fields.append(Field(name, ftype, desc.strip()))
    return Spec(str(raw.get("name", "spec")), str(raw.get("description", "")), tuple(fields))


def output_schema(spec: Spec) -> dict:
    """JSON schema for the model's answer.

    Every field must appear. Each one is {value, quote, page}, and all three may be
    null, which is how the model says "the document doesn't state this" instead of
    guessing.
    """
    def nullable(t: str) -> dict:
        return {"anyOf": [{"type": t}, {"type": "null"}]}

    props = {}
    for f in spec.fields:
        props[f.name] = {
            "type": "object",
            "properties": {
                "value": nullable(f.type),
                "quote": nullable("string"),
                "page": nullable("integer"),
            },
            "required": ["value", "quote", "page"],
            "additionalProperties": False,
        }
    return {
        "type": "object",
        "properties": {
            "fields": {
                "type": "object",
                "properties": props,
                "required": [f.name for f in spec.fields],
                "additionalProperties": False,
            }
        },
        "required": ["fields"],
        "additionalProperties": False,
    }
