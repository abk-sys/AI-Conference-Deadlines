"""FOCS (IEEE Symposium on Foundations of Computer Science) — https://focs.computer.org/<year>/"""
from .base import Adapter


class FOCSAdapter(Adapter):
    series = "focs"
    acronym = "FOCS"
    edition_pattern = r"^FOCS (\d{4})$"

    def site_url(self, year):
        return f"https://focs.computer.org/{year}/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Header: "November 8-11, 2026" / "New York City, USA"
        i = home.find(rf"[A-Z][a-z]+ \d{{1,2}} ?[-–] ?\d{{1,2}}, {year}")
        if i is not None:
            out.set_dates(home.lines[i], home, i)
            out.set_location(home.lines[i + 1], home, i, i + 1)
        # "Important dates" / "Submission deadline" / "<date>"
        top = home.find(r"Important dates")
        if top is None:
            return out.miss("'Important dates' section", home)
        out.labelled("paper", home, r"Submission deadline", 1, start=top, stop=top + 4)
