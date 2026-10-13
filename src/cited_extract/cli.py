"""Command line: `cited-extract extract`, `cited-extract eval`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from .evaluate import load_cases, markdown_table, score_case, summarize
from .spec import load_spec

STATUS_MARK = {
    "verified": "ok", "approximate": "ok~", "not_stated": "-",
    "wrong_page": "WRONG PAGE", "not_found": "NOT FOUND", "missing_quote": "NO QUOTE",
}


def _print_result(result: dict) -> None:
    if result["partial_read"]:
        print(f"Note: read {result['pages_read']} of {result['pages_total']} pages; later pages were not checked.\n")
    width = max(len(n) for n in result["fields"]) + 2
    for name, entry in result["fields"].items():
        check = result["checks"][name]
        value = "not stated" if entry.get("value") is None else entry["value"]
        page = f"p.{entry['page']}" if entry.get("page") else ""
        print(f"{name:<{width}}{str(value):<24}{page:<7}{STATUS_MARK.get(check['status'], check['status'])}")


def _extract_cmd(args) -> int:
    from .extract import extract  # imported here so `eval --cached` works without the SDK configured

    spec = load_spec(args.spec)
    result = extract(args.pdf, spec, model=args.model, max_pages=args.max_pages)
    _print_result(result)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"\nSaved {args.out}")
    return 0


def _eval_cmd(args) -> int:
    cases = load_cases(args.cases)
    if not cases:
        print(f"No cases in {args.cases} (template files are skipped).")
        return 1
    out_dir = Path(args.outputs)
    out_dir.mkdir(parents=True, exist_ok=True)
    per_case = {}
    for path, case in cases:
        cached = out_dir / f"{path.stem}.json"
        if cached.exists() and not args.refresh:
            result = json.loads(cached.read_text(encoding="utf-8"))
        elif args.run:
            from .extract import extract
            result = extract(case["document"], load_spec(case["spec"]), model=args.model)
            cached.write_text(json.dumps(result, indent=2), encoding="utf-8")
        else:
            print(f"{path.stem}: no saved output. Re-run with --run to call the API (this costs money).")
            return 1
        per_case[path.stem] = score_case(result, case["expected"])
    summary = summarize(per_case)
    report = markdown_table(summary, per_case)
    print(report)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv()  # reads .env in the current folder only
    p = argparse.ArgumentParser(prog="cited-extract", description="Extract fields from PDFs with a quote and page for every value, and check every quote.")
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="extract one document")
    e.add_argument("pdf")
    e.add_argument("--spec", required=True, help="path to a spec JSON file")
    e.add_argument("--model")
    e.add_argument("--max-pages", type=int)
    e.add_argument("--out", help="save the full result as JSON")
    e.set_defaults(func=_extract_cmd)

    v = sub.add_parser("eval", help="score saved or fresh extractions against eval/cases")
    v.add_argument("--cases", default="eval/cases")
    v.add_argument("--outputs", default="eval/outputs")
    v.add_argument("--run", action="store_true", help="call the API for cases without saved output")
    v.add_argument("--refresh", action="store_true", help="ignore saved outputs (with --run)")
    v.add_argument("--model")
    v.add_argument("--report", help="write the markdown report here")
    v.set_defaults(func=_eval_cmd)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
