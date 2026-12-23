"""CCTA (IEEE Conference on Control Technology and Applications) — https://ccta<year>.ieeecss.org/"""
from .base import Adapter


class CCTAAdapter(Adapter):
    series = "ccta"
    acronym = "CCTA"
    edition_pattern = r"^CCTA (\d{4})$"

    def site_url(self, year):
        return f"https://ccta{year}.ieeecss.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Banner: "Hiroshima, Japan | August 23 - 25, 2027"
        i = home.find(r".+ \| [A-Z][a-z]+ \d{1,2} ?[-–] ?\d{1,2}, \d{4}")
        if i is not None:
            where, when = home.lines[i].split("|", 1)
            out.set_location(where, home, i)
            out.set_dates(when, home, i)
        # "Important Dates & Deadlines": the date line comes first, then its label.
        top = home.find(r"Important Dates & Deadlines") or 0
        out.labelled("paper", home, r"Full Paper Submission Date", -1, start=top)
