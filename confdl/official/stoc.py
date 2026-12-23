"""STOC (ACM Symposium on Theory of Computing) — https://acm-stoc.org/stoc<year>/"""
import re

from .base import Adapter


class STOCAdapter(Adapter):
    series = "stoc"
    acronym = "STOC"
    edition_pattern = r"^STOC (\d{4}) - "

    def site_url(self, year):
        return f"https://acm-stoc.org/stoc{year}/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "held in Atlanta, Georgia, USA in conjunction with the"
        i = home.find(r"held in .+ in conjunction with the")
        if i is not None:
            out.set_location(re.fullmatch(r"held in (.+) in conjunction with the", home.lines[i]).group(1), home, i)
        # "Conference Dates: June 6-11, 2027"
        j = home.find(r"Conference Dates: .+")
        if j is not None:
            out.set_dates(home.lines[j].split(":", 1)[1], home, j)
        # "STOC Paper Submission Deadline:" / "Monday," / "November 2, 2026"
        out.labelled("paper", home, r"STOC Paper Submission Deadline:", 2)
