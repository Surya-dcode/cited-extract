"""Check every quote against the page it claims to come from.

The model is told to copy quotes word for word. This module checks that it did,
without trusting it. Statuses:

    verified      the quote is on the cited page
    approximate   a very close match is on the cited page (spacing, hyphenation, OCR noise)
                  and every number in the quote appears on that page
    wrong_page    the quote exists, but on a different page
    not_found     the quote is nowhere in the text that was read
    missing_quote a value was returned without a quote
    not_stated    the model said the document doesn't state this (value is null)
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from .pdftext import Page

APPROX_RATIO = 0.90

_PUNCT = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
    " ": " ",
})


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").translate(_PUNCT)
    text = re.sub(r"-\s*\n\s*", "", text)  # words hyphenated across a line break
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers_present(quote: str, page_text: str) -> bool:
    """A near-match must not hide a changed number: every number in the quote must be on the page."""
    page_nums = set(_NUM_RE.findall(page_text))
    return all(n in page_nums for n in _NUM_RE.findall(quote))


def _best_ratio(needle: str, hay: str) -> float:
    """Best similarity of `needle` against any same-length window of `hay`."""
    n = len(needle)
    if not n or not hay:
        return 0.0
    if len(hay) <= n:
        return SequenceMatcher(None, needle, hay).ratio()
    step = max(1, n // 4)
    best = 0.0
    for start in range(0, len(hay) - n + 1, step):
        r = SequenceMatcher(None, needle, hay[start:start + n]).ratio()
        if r > best:
            best = r
            if best == 1.0:
                break
    return best


def check_field(entry: dict, pages: tuple[Page, ...]) -> dict:
    value, quote, page = entry.get("value"), entry.get("quote"), entry.get("page")
    if value is None:
        return {"status": "not_stated"}
    if not quote or not str(quote).strip():
        return {"status": "missing_quote"}

    q = normalize(quote)
    by_number = {p.number: normalize(p.text) for p in pages}

    if page in by_number:
        if q in by_number[page]:
            return {"status": "verified", "page": page}
        ratio = _best_ratio(q, by_number[page])
        if ratio >= APPROX_RATIO and _numbers_present(q, by_number[page]):
            return {"status": "approximate", "page": page, "similarity": round(ratio, 3)}

    for number, text in by_number.items():
        if number != page and q in text:
            return {"status": "wrong_page", "cited_page": page, "found_on_page": number}

    return {"status": "not_found", "cited_page": page}


def verify_all(fields: dict, pages: tuple[Page, ...]) -> dict:
    return {name: check_field(entry or {}, pages) for name, entry in fields.items()}
