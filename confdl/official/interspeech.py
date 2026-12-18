"""Interspeech — official site: https://interspeech<year>.org/"""
from .base import Adapter, PageSpec


class InterspeechAdapter(Adapter):
    series = "interspeech"
    acronym = "Interspeech"
    edition_pattern = r"^Interspeech (\d{4})"

    def site_url(self, year):
        return f"https://interspeech{year}.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("cfp", base + "calls/call_for_papers/")]

    def extract(self, docs, year, out):
        home, cfp = docs["home"], docs["cfp"]
        # Hero: "29 August – 2 September 2027" / "São Paulo, Brazil"
        i = home.find_range(0, 60)
        if i is not None:
            out.set_dates(home.lines[i], home, i)
            out.set_location(home.lines[i + 1], home, i, i + 1)
        # CFP "Important Dates": "09" / "Feb 2027" / "Paper submission deadline"
        top = cfp.find(r"Important Dates") or 0
        out.labelled("paper", cfp, r"Paper submission deadline", (-2, -1), start=top)
