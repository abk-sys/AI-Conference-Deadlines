"""Guess next year's official site from this year's.

Conference sites are usually rebuilt at a new address every year
(``2027.aclweb.org`` -> ``2028.aclweb.org``, ``aistats2027`` -> ``aistats2028``,
``aaai-27`` -> ``aaai-28``, ``/Conferences/2027`` -> ``/Conferences/2028``).  For the
newest known edition of every series we build the next-year candidate URL and add it
to the inventory only if it is actually live *and* identifies itself as the new
edition.  A guess that is not confirmed is recorded as pending and never collected.
"""
from __future__ import annotations

import re

from .http import CrawlRefused, FetchError, Unreachable
from .official import ADAPTERS
from .official.base import Doc


def bump_year(url: str, year: int, step: int = 1) -> str:
    """Replace year tokens for ``year`` in ``url`` with ``year + 1``.

    Four-digit years are replaced wherever they stand alone; two-digit years only when
    they directly follow letters or a separator and end a path/host segment
    (``aaai-27/`` or ``icml27.``), to avoid touching unrelated numbers.
    """
    nxt = year + step
    out = re.sub(rf"(?<!\d){year}(?!\d)", str(nxt), url)
    if out != url:
        return out
    scheme, sep, rest = url.partition("://")
    rest = re.sub(rf"(?<=[A-Za-z\-_]){year % 100:02d}(?=[/.\-_]|$)", f"{nxt % 100:02d}", rest)
    return scheme + sep + rest


def interval(series: str) -> int:
    adapter = ADAPTERS.get(series)
    return adapter.interval if adapter else 1


def candidate_url(series: str, year: int, url: str) -> str:
    adapter, step = ADAPTERS.get(series), interval(series)
    return (adapter and adapter.site_url(year + step)) or bump_year(url, year, step)


def shows_edition(series: str, year: int, doc: Doc) -> str | None:
    """Return the line proving ``doc`` is the ``year`` edition, else ``None``."""
    adapter = ADAPTERS.get(series)
    if adapter:
        rx = re.compile(adapter.edition_pattern, re.I)
        for line in doc.lines:
            m = rx.search(line)
            if m:   # the first edition marker decides, exactly as during collection
                y = int(m.group(1)) if len(m.group(1)) == 4 else 2000 + int(m.group(1))
                return line if y == year else None
        return None
    # No adapter for this series yet: require "<ACRONYM> <year>" (or 'yy) in the page's first lines.
    rx = re.compile(rf"\b{re.escape(series)}[\s\-’']*(?:{year}|{year % 100:02d})\b", re.I)
    return next((ln for ln in doc.lines[:40] if rx.search(ln)), None)


def probe(series: str, year: int, url: str, client) -> dict:
    """Check whether the next edition's site exists.  Returns a rollover record."""
    nxt = year + interval(series)
    cand = candidate_url(series, year, url)
    rec = {"series": series, "year": nxt, "url": cand, "guessed_from": url, "status": "pending"}
    try:
        page = client.get(cand)
    except Unreachable:
        return rec | {"detail": "not live yet (host does not exist or is unreachable)"}
    except CrawlRefused as exc:
        return rec | {"detail": f"not checked: {exc}"}
    except FetchError as exc:
        return rec | {"detail": f"not live yet ({exc})"}
    if cand != url and str(year) in page.final_url and str(nxt) not in page.final_url:
        return rec | {"detail": f"redirects back to the {year} site ({page.final_url})"}
    proof = shows_edition(series, nxt, Doc.from_html(page.final_url, page.html))
    if proof is None:
        return rec | {"detail": f"reachable, but the page does not identify itself as the {nxt} edition"}
    return rec | {"status": "live", "detail": f"page identifies itself: {proof[:120]!r}"}
