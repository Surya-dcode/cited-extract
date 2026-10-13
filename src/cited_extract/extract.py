"""Ask the model to fill a spec from a document, then check its quotes."""
from __future__ import annotations

import json
import os
from pathlib import Path

import anthropic

from .pdftext import load_pages, render_for_model
from .spec import Spec, output_schema
from .verify import verify_all

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_MAX_PAGES = 80
# Models that accept server-side refusal fallback in its "default" form.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-sonnet-5-5"}

SYSTEM = """You extract specific facts from a document into fixed fields.

Rules:
- Use only the document. Never fill a field from general knowledge.
- If the document does not state a field, set value, quote and page to null. "Not stated" is a correct answer; a guess is a wrong one.
- For every value you return, copy a short quote word for word from the page that supports it, and give that page's number from the <page number="N"> tag.
- Follow each field's description for units and format. Convert units only when the description asks for it.
"""


class ExtractionError(RuntimeError):
    pass


def _user_prompt(spec: Spec, doc_text: str) -> str:
    lines = [f"Spec: {spec.name}. {spec.description}".strip(), "", "Fields:"]
    lines += [f"- {f.name} ({f.type}): {f.description}" for f in spec.fields]
    lines += ["", "Document:", doc_text]
    return "\n".join(lines)


def extract(
    pdf_path: str | Path,
    spec: Spec,
    *,
    model: str | None = None,
    max_pages: int | None = None,
    client: anthropic.Anthropic | None = None,
) -> dict:
    model = model or os.environ.get("CITED_EXTRACT_MODEL", DEFAULT_MODEL)
    max_pages = max_pages or int(os.environ.get("CITED_EXTRACT_MAX_PAGES", DEFAULT_MAX_PAGES))
    doc = load_pages(pdf_path, max_pages)
    if not any(p.text for p in doc.pages):
        raise ExtractionError(f"{pdf_path}: no text found (scanned PDF? run OCR first)")

    client = client or anthropic.Anthropic()
    kwargs = dict(
        model=model,
        max_tokens=16000,
        system=SYSTEM,
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": output_schema(spec)},
        },
        messages=[{"role": "user", "content": _user_prompt(spec, render_for_model(doc))}],
    )
    if model in FALLBACK_MODELS:
        # If the model declines, the API re-runs the request on its recommended fallback model.
        response = client.beta.messages.create(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    else:
        response = client.messages.create(**kwargs)

    if response.stop_reason == "refusal":
        raise ExtractionError(f"model declined the request: {getattr(response, 'stop_details', None)}")
    if response.stop_reason == "max_tokens":
        raise ExtractionError("answer was cut off at max_tokens; try fewer fields or pages")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise ExtractionError(f"no text in response (stop_reason={response.stop_reason})")

    fields = json.loads(text)["fields"]
    return {
        "document": str(pdf_path),
        "spec": spec.name,
        "model": response.model,
        "pages_read": len(doc.pages),
        "pages_total": doc.total_pages,
        "partial_read": doc.partial,
        "fields": fields,
        "checks": verify_all(fields, doc.pages),
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    }
