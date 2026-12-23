"""IFAC conference calendar — https://ifac-control.org/conferences/<series>-<year>/

IFAC lists the conferences it sponsors or co-sponsors, each on its own page with a "Key dates"
box:   "31" / "OCT 2026" / "Submission deadline" … "13" / "JUL 2027" / "Start date" / "13-16 July 2027"
"""
from ..dates import parse_date, parse_range
from ..official.base import html_lines

NAME = "IFAC conference calendar"
PAGE = "https://ifac-control.org/conferences/{series}-{year}/"


def parse(lines: list[str], series: str, year: int) -> dict | None:
    title = f"{series.upper()} {year}"
    if not lines or not lines[0].startswith(title + " - "):
        return None
    try:
        k = lines.index("Key dates")
        j = lines.index("Submission deadline", k)
    except ValueError:
        return None
    date_text = f"{lines[j - 2]} {lines[j - 1]}"
    date = parse_date(date_text)
    if j - 2 <= k - 1 or date is None:
        return None
    out = {"edition_quote": lines[0], "location": None, "dates": None,
           "deadlines": [{"kind": "paper", "track": "", "label": "Submission deadline", "date": date,
                          "date_text": date_text, "quote": " ".join(lines[j - 2:j + 1])}]}
    if "Start date" in lines[j:j + 8]:
        s = lines.index("Start date", j)
        rng = parse_range(lines[s + 1], year) if s + 1 < len(lines) else None
        if rng:
            out["dates"] = (lines[s + 1], " ".join(lines[s:s + 2]), rng)
    return out


def lookup(ref: dict, series: str, year: int, client) -> dict | None:
    url = PAGE.format(series=series, year=year)
    found = parse(html_lines(client.get(url).html), series, year)
    if found:
        found.update(url=url, human_url=url, name=NAME)
    return found
