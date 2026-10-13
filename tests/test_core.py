"""Offline tests: no API calls, no network."""
import json
from pathlib import Path

import pytest

from cited_extract.evaluate import score_case, summarize
from cited_extract.pdftext import DocText, Page, render_for_model
from cited_extract.spec import SpecError, load_spec, output_schema, parse_spec
from cited_extract.verify import check_field, normalize, verify_all

ROOT = Path(__file__).resolve().parents[1]

PAGES = (
    Page(1, "Product overview.\nThe device operates from 1.8 V to 3.6 V."),
    Page(2, "Operating tempera-\nture range is -40°C to +85°C. Flash: 2 MB."),
)


# --- specs ---------------------------------------------------------------

@pytest.mark.parametrize("path", sorted((ROOT / "specs").glob("*.json")))
def test_example_specs_load(path):
    spec = load_spec(path)
    schema = output_schema(spec)
    assert set(schema["properties"]["fields"]["required"]) == {f.name for f in spec.fields}


def test_spec_rejects_bad_input():
    with pytest.raises(SpecError):
        parse_spec({"fields": []})
    with pytest.raises(SpecError):
        parse_spec({"fields": [{"name": "Bad Name", "type": "string", "description": "x"}]})
    with pytest.raises(SpecError):
        parse_spec({"fields": [{"name": "a", "type": "date", "description": "x"}]})
    with pytest.raises(SpecError):
        parse_spec({"fields": [{"name": "a", "type": "string", "description": ""}]})


def test_schema_allows_null_everywhere():
    spec = parse_spec({"fields": [{"name": "v", "type": "number", "description": "volts"}]})
    field = output_schema(spec)["properties"]["fields"]["properties"]["v"]
    for key in ("value", "quote", "page"):
        assert {"type": "null"} in field["properties"][key]["anyOf"]
    assert field["additionalProperties"] is False


# --- quote checking --------------------------------------------------------

def test_normalize_joins_hyphenated_words_and_quotes():
    assert normalize("tempera-\nture  “range”") == 'temperature "range"'


def test_verified_on_cited_page():
    r = check_field({"value": 3.6, "quote": "operates from 1.8 V to 3.6 V", "page": 1}, PAGES)
    assert r["status"] == "verified"


def test_verified_across_line_break_hyphen():
    r = check_field({"value": 85, "quote": "temperature range is -40°C to +85°C", "page": 2}, PAGES)
    assert r["status"] == "verified"


def test_wrong_page_is_flagged():
    r = check_field({"value": 2048, "quote": "Flash: 2 MB", "page": 1}, PAGES)
    assert r == {"status": "wrong_page", "cited_page": 1, "found_on_page": 2}


def test_made_up_quote_is_flagged():
    r = check_field({"value": 5.0, "quote": "operates from 1.8 V to 5.0 V", "page": 1}, PAGES)
    assert r["status"] == "not_found"  # a close match with a changed number must not pass
    r = check_field({"value": 133, "quote": "maximum clock is 133 MHz", "page": 1}, PAGES)
    assert r["status"] == "not_found"


def test_not_stated_and_missing_quote():
    assert check_field({"value": None, "quote": None, "page": None}, PAGES)["status"] == "not_stated"
    assert check_field({"value": 1, "quote": "", "page": 1}, PAGES)["status"] == "missing_quote"


def test_verify_all_covers_every_field():
    out = verify_all({"a": {"value": None}, "b": {"value": 1, "quote": "Flash: 2 MB", "page": 2}}, PAGES)
    assert out["a"]["status"] == "not_stated" and out["b"]["status"] == "verified"


# --- rendering and scoring ---------------------------------------------------

def test_render_tags_pages_and_reports_partial():
    doc = DocText(PAGES[:1], total_pages=2)
    assert '<page number="1">' in render_for_model(doc) and doc.partial


def test_scoring_counts_invented_values():
    result = {
        "fields": {
            "v_max": {"value": 3.6, "quote": "operates from 1.8 V to 3.6 V", "page": 1},
            "clock": {"value": 133, "quote": "maximum clock is 133 MHz", "page": 1},
            "pkg": {"value": None, "quote": None, "page": None},
        },
    }
    result["checks"] = verify_all(result["fields"], PAGES)
    c = score_case(result, {"v_max": 3.6, "clock": None, "pkg": None})
    assert (c["correct"], c["invented"], c["correctly_not_stated"]) == (1, 1, 1)
    assert (c["quotes_checked"], c["quotes_ok"]) == (2, 1)
    s = summarize({"case": c})
    assert s["value_accuracy_pct"] == 100.0 and s["invented_value_rate_pct"] == 50.0


def test_close_match_with_same_numbers_is_approximate():
    r = check_field({"value": 3.6, "quote": "The device operates from 1.8V to 3.6 V", "page": 1}, PAGES)
    assert r["status"] in {"verified", "approximate"}
