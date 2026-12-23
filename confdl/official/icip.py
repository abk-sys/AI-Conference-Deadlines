"""ICIP (IEEE International Conference on Image Processing) — https://<year>.ieeeicip.org/"""
from .base import Adapter, PageSpec


class ICIPAdapter(Adapter):
    series = "icip"
    acronym = "ICIP"
    edition_pattern = r"^IEEE ICIP (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.ieeeicip.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "important-dates/")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "29 November – 3 December 2027, Singapore"
        i = home.find(r"\d{1,2} [A-Z][a-z]+ [-–] \d{1,2} [A-Z][a-z]+ \d{4}, .+")
        if i is not None:
            when, where = home.lines[i].rsplit(", ", 1)
            out.set_dates(when, home, i)
            out.set_location(where, home, i)
        # Table rows: event line, then the date line.
        top = dates.find(r"PAPER SUBMISSION") or 0
        out.labelled("paper", dates, r"Regular & Special Session Paper Submission Deadline.*", 1, start=top)
