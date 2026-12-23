"""ALT (Algorithmic Learning Theory) — https://algorithmiclearningtheory.org/alt<year>/"""
from .base import Adapter, PageSpec


class ALTAdapter(Adapter):
    series = "alt"
    acronym = "ALT"
    edition_pattern = r"^ALT (\d{4})$"

    def site_url(self, year):
        return f"https://algorithmiclearningtheory.org/alt{year}/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("cfp", base + "call-for-papers/")]

    def extract(self, docs, year, out):
        home, cfp = docs["home"], docs["cfp"]
        # Hero: "Leiden, Netherlands" / "March 9-12, 2027" / "ALT 2027"
        i = home.find(rf"ALT {year}")
        if i is not None and i >= 2:
            out.set_location(home.lines[i - 2], home, i - 2, i)
            out.set_dates(home.lines[i - 1], home, i - 2, i)
        # CFP "Important Dates": "Paper submission deadline:" / "<date>"
        top = cfp.find(r"Important Dates") or 0
        out.labelled("paper", cfp, r"Paper submission deadline:", 1, start=top)
