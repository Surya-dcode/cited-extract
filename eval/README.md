# Eval set

1. Download 10 to 20 public PDFs into `eval/docs/` (they are gitignored, so you never redistribute them). Record each source URL below.
2. For each, copy `cases/_template.json` to `cases/<short-name>.json`, drop the `"template": true` line, and fill `expected` by reading the PDF yourself.
3. Include some fields each document genuinely does not state, set to null. They measure how often the model invents values.
4. Run `cited-extract eval --run --report eval/RESULTS.md`. Saved outputs in `eval/outputs/` are reused next time, so re-scoring is free.

## Sources

| Case | Document | URL |
|---|---|---|
|  |  |  |
