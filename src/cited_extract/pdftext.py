"""PDF to per-page text.

The same page text is sent to the model and used to check its quotes, so a quote
can only pass if it really is on the page the model named.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass(frozen=True)
class Page:
    number: int  # 1-based
    text: str


@dataclass(frozen=True)
class DocText:
    pages: tuple[Page, ...]  # the pages that were read
    total_pages: int

    @property
    def partial(self) -> bool:
        return len(self.pages) < self.total_pages


def load_pages(path: str | Path, max_pages: int | None = None) -> DocText:
    reader = PdfReader(str(path))
    total = len(reader.pages)
    limit = total if max_pages is None else min(total, max_pages)
    pages = tuple(
        Page(i + 1, (reader.pages[i].extract_text() or "").strip()) for i in range(limit)
    )
    return DocText(pages, total)


def render_for_model(doc: DocText) -> str:
    """Page-tagged text, so the model can cite page numbers."""
    return "\n\n".join(f'<page number="{p.number}">\n{p.text}\n</page>' for p in doc.pages)
