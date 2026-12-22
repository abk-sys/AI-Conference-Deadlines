"""EACL — official site: https://<year>.eacl.org/"""
from .base import Adapter


class EACLAdapter(Adapter):
    series = "eacl"
    acronym = "EACL"
    edition_pattern = r"\bEACL (\d{4}) will\b"

    def site_url(self, year):
        return f"https://{year}.eacl.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Header: two title lines / "Athens, Greece" / "March 9-14, 2027"
        t = home.find(r"of the Association for Computational Linguistics", 0, 20)
        if t is not None:
            out.set_location(home.lines[t + 1], home, t, t + 1)
            out.set_dates(home.lines[t + 2], home, t, t + 2)
        # "Important Dates": EACL papers are submitted through ACL Rolling Review.
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"ARR submission deadline.*", 1, start=top)
