"""UAI — official site: https://www.auai.org/uai<year>/"""
from .base import Adapter, PageSpec


class UAIAdapter(Adapter):
    series = "uai"
    acronym = "UAI"
    edition_pattern = r"^uai(\d{4})$"

    def site_url(self, year):
        return f"https://www.auai.org/uai{year}/"

    def pages(self, url, year):
        # The association home page (www.auai.org) only links to the per-year conference site.
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "important_dates")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Header: "Menu" / "Toronto, Canada" / "16 – 20 August, 2027"
        i = home.find(r"Menu")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 2], home, i, i + 2)
        # Important Dates, "Deadlines" table: "<label>" / "<date> (23:59 Anywhere on Earth, AoE)"
        top = dates.find(r"Deadlines") or 0
        out.labelled("paper", dates, r"Paper submission deadline.*", 1, start=top)
