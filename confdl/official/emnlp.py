"""EMNLP — official site: https://<year>.emnlp.org/"""
from .base import Adapter


class EMNLPAdapter(Adapter):
    series = "emnlp"
    acronym = "EMNLP"
    edition_pattern = r"\(EMNLP (\d{4})\)"

    def site_url(self, year):
        return f"https://{year}.emnlp.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "... (EMNLP 2026) will be held in" / "Budapest, Hungary"
        i = home.find(r".*\(EMNLP \d{4}\) will be held in")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"ARR submission deadline.*", 1, start=top)
        # Table row: "Main Conference (...)" / "October 24 - 29, 2026"
        j = home.find(r"Main Conference\b.*", top)
        if j is not None:
            out.set_dates(home.lines[j + 1], home, j, j + 1)
