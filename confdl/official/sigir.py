"""SIGIR — official site: https://sigir<year>.org/"""
from .base import Adapter, PageSpec


class SIGIRAdapter(Adapter):
    series = "sigir"
    acronym = "SIGIR"
    edition_pattern = r"^SIGIR (\d{4})$"

    def site_url(self, year):
        return f"https://sigir{year}.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("tracks", base + "pages/submit-tracks.html")]

    def extract(self, docs, year, out):
        home, tracks = docs["home"], docs["tracks"]
        # Hero: "SIGIR 2027" / full name / "July 19-24, 2027" / venue / "San Jose, California, USA"
        i = home.find(rf"SIGIR {year}")
        if i is not None:
            out.set_dates(home.lines[i + 2], home, i, i + 2)
            out.set_location(home.lines[i + 4], home, i, i + 4)
        # Tracks page, "Full Papers Track": "<label>" followed by the date.
        out.labelled("paper", tracks, r"Full paper submission", 1)
        out.labelled("abstract", tracks, r"Full paper abstract submission", 1, required=False)
