# cited-extract

Pull specific facts out of any PDF, with an exact quote and page number for every value, and **check every quote against the page it claims to come from.**

LLMs are good at sounding right. When you extract numbers from long documents, a fluent answer you can't check is worse than no answer. This tool makes the model show its work and then verifies it in code, without trusting it.

## What it does differently

- **"Not stated" is a valid answer.** Every field can come back empty. Most extraction setups force a value into every slot, which is exactly when models invent one.
- **Every value carries a verbatim quote and a page number.**
- **Quotes are checked in code.** Each quote is matched against the text of the page it cites: `verified`, `approximate`, `wrong_page`, `not_found` or `missing_quote`.
- **It says when it didn't read everything.** Long documents are cut at a page limit, and the result reports pages read vs total instead of looking complete.
- **Any document type.** You describe the fields in a small JSON spec. Examples for datasheets, annual reports and research papers are in `specs/`.
- **An eval that measures invented values**, not just accuracy.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # add your own API key; set a spend limit in the Console
cited-extract extract path/to/datasheet.pdf --spec specs/product_datasheet.json --out out.json
```

Each field prints as one line: name, value (or `not stated`), cited page, and the quote check (`ok`, `ok~` for a close match, `WRONG PAGE`, `NOT FOUND`, `NO QUOTE`). The saved JSON has every value, quote and page, plus `pages_read`, `pages_total` and `partial_read`.

## Writing a spec

```json
{
  "name": "product_datasheet",
  "description": "Key limits from a component datasheet.",
  "fields": [
    {"name": "supply_voltage_max_v", "type": "number",
     "description": "Maximum recommended operating supply voltage, in volts."}
  ]
}
```

Types: `string`, `number`, `integer`, `boolean`. The description is the model's only instruction for that field, so put units and conversions there.

## Evaluation

See `eval/README.md`. Cases are hand-checked answers for public documents; `null` means the document doesn't state the field. The report gives value accuracy, the **invented-value rate** on fields the document doesn't state, and the share of quotes that verified.

Results on a public eval set will be published here.

## How it works

1. `pdftext.py` extracts text per page with pypdf and tags each page.
2. `extract.py` sends the spec and the tagged pages to Claude with structured output, so the answer always matches a JSON schema where every field is `{value, quote, page}` and may be null.
3. `verify.py` normalizes text (Unicode, quotes, dashes, line-break hyphenation, whitespace) and checks each quote against its cited page, then other pages, then a fuzzy match.
4. `evaluate.py` scores saved outputs against hand-checked cases.

## Limits

- Text-based PDFs only. Scanned PDFs need OCR first.
- Tables that pypdf flattens badly can produce quotes that match only approximately.
- A verified quote proves the text is on the page, not that the value was read from it correctly. The eval measures that part.

## License

MIT
