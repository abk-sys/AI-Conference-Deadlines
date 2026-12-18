"""NAACL — official site: https://<year>.naacl.org/"""
from .base import Adapter


class NAACLAdapter(Adapter):
    series = "naacl"
    acronym = "NAACL"
    edition_pattern = r"\(NAACL (\d{4})\)"

    def site_url(self, year):
        return f"https://{year}.naacl.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "... (NAACL 2027) will take place in" / "San Francisco, California" / ", from" / "June 1 - 5, 2027"
        i = home.find(r".*\(NAACL \d{4}\) will take place in")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 3], home, i, i + 3)
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"Main submission deadline \(ARR\)", 1, start=top)
