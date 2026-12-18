"""Helpers for conferences hosted on the shared "Conferences/<year>/Dates" platform
(neurips.cc, icml.cc, iclr.cc, *.thecvf.com, eccv.ecva.net).

Only URL construction and the location of the deadline table are shared.  Which row
is the paper deadline differs per conference and is declared in each adapter.
"""
from .base import Doc, PageSpec


def platform_pages(base: str, year: int) -> list[PageSpec]:
    return [PageSpec("home", f"{base}/Conferences/{year}"),
            PageSpec("dates", f"{base}/Conferences/{year}/Dates")]


def deadline_table_start(doc: Doc) -> int:
    """Rows of the dates table follow the "Dates and Deadlines" heading."""
    return doc.find(r"Dates and Deadlines") or 0
