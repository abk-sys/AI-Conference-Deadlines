"""ICLR — official site: https://iclr.cc/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class ICLRAdapter(Adapter):
    series = "iclr"
    acronym = "ICLR"
    edition_pattern = r"^ICLR (\d{4})$"
    BASE = "https://iclr.cc"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "ICLR <year>" / full name / city / dates
        i = home.find(rf"ICLR {year}")
        if i is not None:
            out.set_location(home.lines[i + 2], home, i, i + 2)
            out.set_dates(home.lines[i + 3], home, i, i + 3)
        top = deadline_table_start(dates)
        sec = dates.find(r"Paper Submissions?", top) or top
        out.labelled("paper", dates, r"Paper Deadline", 1, start=sec)
        out.labelled("abstract", dates, r"Abstract Deadline", 1, start=sec, required=False)
