"""ICME — official site: https://<year>.ieeeicme.org/"""
from .base import Adapter, PageSpec


class ICMEAdapter(Adapter):
    series = "icme"
    acronym = "ICME"
    edition_pattern = r"^ICME (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.ieeeicme.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "about/important-dates")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner line: "Xiamen, China | July 13-17, 2027"
        i = home.find(r"[^|]+ \| [A-Za-z]+ \d{1,2}\s*[-–][^|]*\d{4}")
        if i is not None:
            loc, when = (x.strip() for x in home.lines[i].split("|"))
            out.set_location(loc, home, i)
            out.set_dates(when, home, i)
        # Important Dates list: "Dec 30, 2026" / "Regular Paper Submission Deadline"
        out.labelled("paper", dates, r"Regular Paper Submission Deadline", -1)
