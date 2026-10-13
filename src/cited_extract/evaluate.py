"""Score extractions against hand-checked answers.

A case is a JSON file in eval/cases/:

    {
      "document": "eval/docs/some-datasheet.pdf",
      "spec": "specs/product_datasheet.json",
      "expected": {"supply_voltage_max_v": 3.6, "flash_kb": null, ...}
    }

null in "expected" means "the document does not state this". That is what lets
the eval measure the thing that matters most: how often the model invents a value.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .verify import normalize

NUM_REL_TOL = 0.01


def _matches(predicted, expected) -> bool:
    if isinstance(expected, bool) or isinstance(predicted, bool):
        return predicted is expected
    if isinstance(expected, (int, float)) and isinstance(predicted, (int, float)):
        return math.isclose(predicted, expected, rel_tol=NUM_REL_TOL, abs_tol=1e-9)
    if isinstance(expected, str) and isinstance(predicted, str):
        return normalize(predicted) == normalize(expected)
    return False


def score_case(result: dict, expected: dict) -> dict:
    c = dict(correct=0, wrong=0, missed=0, invented=0, correctly_not_stated=0,
             quotes_checked=0, quotes_ok=0, fields=len(expected))
    for name, exp in expected.items():
        entry = (result.get("fields") or {}).get(name) or {}
        pred = entry.get("value")
        status = ((result.get("checks") or {}).get(name) or {}).get("status")
        if pred is not None:
            c["quotes_checked"] += 1
            c["quotes_ok"] += status in ("verified", "approximate")
        if exp is None:
            if pred is None:
                c["correctly_not_stated"] += 1
            else:
                c["invented"] += 1
        elif pred is None:
            c["missed"] += 1
        elif _matches(pred, exp):
            c["correct"] += 1
        else:
            c["wrong"] += 1
    return c


def summarize(per_case: dict[str, dict]) -> dict:
    t = {k: sum(c[k] for c in per_case.values()) for k in next(iter(per_case.values()))}
    stated = t["correct"] + t["wrong"] + t["missed"]
    not_stated = t["correctly_not_stated"] + t["invented"]
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    return {
        "cases": len(per_case),
        "fields": t["fields"],
        "value_accuracy_pct": pct(t["correct"], stated),
        "invented_value_rate_pct": pct(t["invented"], not_stated),
        "missed_rate_pct": pct(t["missed"], stated),
        "quote_verified_pct": pct(t["quotes_ok"], t["quotes_checked"]),
        "totals": t,
    }


def load_cases(cases_dir: str | Path) -> list[tuple[Path, dict]]:
    out = []
    for p in sorted(Path(cases_dir).glob("*.json")):
        case = json.loads(p.read_text(encoding="utf-8"))
        if case.get("template"):
            continue
        out.append((p, case))
    return out


def markdown_table(summary: dict, per_case: dict[str, dict]) -> str:
    rows = ["| Case | Correct | Wrong | Missed | Invented | Not stated (correct) | Quotes verified |",
            "|---|---|---|---|---|---|---|"]
    for name, c in per_case.items():
        q = f"{c['quotes_ok']}/{c['quotes_checked']}"
        rows.append(f"| {name} | {c['correct']} | {c['wrong']} | {c['missed']} | {c['invented']} | {c['correctly_not_stated']} | {q} |")
    s = summary
    head = (f"**{s['cases']} documents, {s['fields']} fields.** Value accuracy {s['value_accuracy_pct']}%, "
            f"invented values {s['invented_value_rate_pct']}% of not-stated fields, "
            f"quotes verified {s['quote_verified_pct']}%.\n\n")
    return head + "\n".join(rows) + "\n"
