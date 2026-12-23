"""HSCC + ICCPS (merged from 2027; hscc.acm.org/<year>/ redirects to each year's own host)."""
from .base import Adapter, PageSpec


class HSCCAdapter(Adapter):
    series = "hscc"
    acronym = "HSCC+ICCPS"
    edition_pattern = r"^HSCC\+ICCPS (\d{4})$"

    def pages(self, url, year):
        base = url.rstrip("/") + "/"
        return [PageSpec("home", base), PageSpec("dates", base + "dates/")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Hero: "Conference" / "May 17–20, 2027" / "Boulder, Colorado"
        i = home.find(r"Conference")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
            out.set_location(home.lines[i + 2], home, i, i + 2)
        # Dates page: label line, then the date; a moved date reads "<old>" / "replaced by" / "<new>".
        top = dates.find(r"Important dates") or 0
        out.labelled("paper", dates, r"Paper submission deadline", 1, start=top)
        a = dates.find(r"Abstract registration deadline", top)
        if a is not None:
            moved = a + 2 < len(dates.lines) and dates.lines[a + 2].lower() == "replaced by"
            out.deadline("abstract", dates, a, a + 3 if moved else a + 1)
