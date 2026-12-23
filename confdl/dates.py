"""Strict parsing of date strings that an adapter has already located.

These helpers never search a page: an adapter hands them the exact text it found
next to a known label, and they either return an unambiguous value or ``None``.
"""
from __future__ import annotations

import datetime as dt
import re

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MONTH = r"(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_DAY = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
_YEAR = r"(?:(?P<year>(?:19|20)\d{2})|['’](?P<yy>\d{2}))"
_MDY = re.compile(rf"\b{_MONTH}\s+{_DAY}(?!\d)(?:\s*,?\s*{_YEAR})?", re.I)
_DMY = re.compile(rf"(?<![\d:]){_DAY}\s+(?:of\s+)?{_MONTH}(?:\s*,?\s*{_YEAR})?", re.I)


# "16 – 20 August", "April 23rd - May 7th", "August 7 to 13": a span of days, not one date.
_RANGE = re.compile(r"\d(?:st|nd|rd|th)?\s*(?:[-–—]|\bto\b|\bthrough\b)\s*(?:[A-Za-z]+\.?,?\s+){0,2}\d", re.I)


_SLASH = re.compile(r"\((\d{1,2})/(\d{1,2})\)")
# "06/15/26": all-numeric.  Only read when one of the first two numbers is above 12, so that
# month and day cannot be confused; "05/06/26" is refused rather than guessed.
_NUMERIC = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/((?:20)?\d{2})(?![\d/])")


def _build(m: re.Match, default_year: int | None) -> dt.date | None:
    year = m.group("year") or (m.group("yy") and "20" + m.group("yy")) or default_year
    if not year:
        return None
    try:
        return dt.date(int(year), MONTHS[m.group("mon").lower()[:3]], int(m.group("day")))
    except ValueError:
        return None


def parse_date(text: str, default_year: int | None = None) -> dt.date | None:
    """Return the single calendar date written in ``text``.

    Accepts forms such as ``January 4, 2027``, ``Jan 14 '27 (Anywhere on Earth)``,
    ``Friday, 30 April 2027`` and ``February 26th, 2027 (23:59 AoE)``.  A missing
    year is only filled in from ``default_year``.  Returns ``None`` when the text
    holds no date, or more than one distinct date (e.g. a range).
    """
    if _RANGE.search(text):
        return None
    days, found = set(), set()
    if default_year:
        for m in _SLASH.finditer(text):          # "(5/28)": month/day, US order
            try:
                found.add(dt.date(default_year, int(m.group(1)), int(m.group(2))))
                days.add((int(m.group(1)), int(m.group(2))))
            except ValueError:
                pass
    for m in _NUMERIC.finditer(text):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3)) % 100 + 2000
        if (a > 12) == (b > 12):
            return None
        month, day = (a, b) if b > 12 else (b, a)
        try:
            found.add(dt.date(y, month, day))
            days.add((month, day))
        except ValueError:
            return None
    for rx in (_MDY, _DMY):
        for m in rx.finditer(text):
            days.add((m.group("mon").lower()[:3], int(m.group("day"))))
            d = _build(m, default_year)
            if d:
                found.add(d)
    return found.pop() if len(found) == 1 and len(days) == 1 else None


def parse_range(text: str, default_year: int | None = None) -> tuple[dt.date, dt.date] | None:
    """Parse a conference date range such as ``July 31 – August 6, 2027``,
    ``16-21 May 2027`` or ``Monday, Jan 4 through Friday, Jan 8, 2027``."""
    years = re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text)
    if len(set(years)) > 1:
        return None
    year = int(years[0]) if years else default_year
    if not year:
        return None
    stripped = re.sub(r"(?<!\d)(?:19|20)\d{2}(?!\d)", " ", text)
    months = [(m.start(), MONTHS[m.group(1).lower()[:3]]) for m in re.finditer(
        r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", stripped, re.I)]
    days = [(m.start(), int(m.group(1))) for m in re.finditer(
        r"(?<![\d:])(\d{1,2})(?:st|nd|rd|th)?(?![\d:])", stripped)]
    if not months or len(months) > 2 or len(days) != 2:
        return None

    month_first = months[0][0] < days[0][0]      # "August 30 – September 3" vs "29 November – 3 December"

    def month_for(pos: int) -> int:
        if month_first:
            return [mm for mm in months if mm[0] < pos][-1][1]
        return ([mm for mm in months if mm[0] > pos] or months[-1:])[0][1]

    if len(months) == 1:
        m1 = m2 = months[0][1]
    else:
        m1, m2 = month_for(days[0][0]), month_for(days[1][0])
    try:
        start, end = dt.date(year, m1, days[0][1]), dt.date(year, m2, days[1][1])
    except ValueError:
        return None
    return (start, end) if start <= end else None
