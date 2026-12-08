# cited-extract

Pull specific facts out of any PDF with an exact quote and page number for every value, then check each quote against the page it claims to come from.

LLMs are good at sounding right, which is a problem when you're pulling numbers out of a long document: a fluent answer you can't check is worse than no answer. So the tool makes the model show its work, then checks that work in code instead of trusting it.

## What it does differently

- "Not stated" is a valid answer, so every field can come back empty. Most extraction setups force a value into every slot, and that is exactly when models invent one.
- Every value comes with a verbatim quote and a page number.
- Quotes are checked in code. Each one is matched against the text of the page it cites and gets one of five statuses: `verified`, `approximate`, `wrong_page`, `not_found` or `missing_quote`.
- It tells you when it didn't read everything. Long documents are cut off at a page limit, and the result reports pages read against the total so a partial read doesn't look complete.
- It works on any document type. You describe the fields you want in a small JSON spec; `specs/` has examples for datasheets, annual reports and research papers.
- The eval measures how often the model invents values, as well as how accurate it is.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env          # add your own API key; set a spend limit in the Console
cited-extract extract path/to/datasheet.pdf --spec specs/product_datasheet.json --out out.json
```

Each field prints on one line: name, value (or `not stated`), cited page, and the result of the quote check (`ok`, `ok~` for a close match, `WRONG PAGE`, `NOT FOUND`, `NO QUOTE`). The saved JSON has every value, quote and page, plus `pages_read`, `pages_total` and `partial_read`.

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

See `eval/README.md`. Each case is a set of hand-checked answers for a public document, where `null` means the document doesn't state the field. The report gives value accuracy, the invented-value rate (how often a value comes back for a field the document doesn't state), and the share of quotes that verified.

Results on a public eval set will be published here.

## How it works

1. `pdftext.py` extracts the text of each page with pypdf and tags it with its page number.
2. `extract.py` sends the spec and the tagged pages to Claude with structured output, so the answer always matches a JSON schema in which every field is `{value, quote, page}` and any field may be null.
3. `verify.py` normalizes text (Unicode, quotes, dashes, line-break hyphenation, whitespace) and checks each quote against its cited page first, then the other pages, then falls back to a fuzzy match.
4. `evaluate.py` scores saved outputs against hand-checked cases.

## Limits

- It only handles text-based PDFs. Scanned PDFs need OCR first.
- When pypdf flattens a table badly, quotes from it may only match approximately.
- A verified quote proves the text is on the page. It doesn't prove the value was read from it correctly; the eval is what measures that.

## License

MIT
