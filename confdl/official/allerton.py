"""Allerton Conference on Communication, Control, and Computing — https://allerton.csl.illinois.edu/"""
import re

from .base import Adapter


class AllertonAdapter(Adapter):
    series = "allerton"
    acronym = "Allerton"
    edition_pattern = r"^The (\d{4}) conference will be held at the$"

    def site_url(self, year):
        return "https://allerton.csl.illinois.edu/"      # one address, updated in place every year

    def extract(self, docs, year, out):
        home = docs["home"]
        # "The 62nd Allerton Conference on Communication, Control, and Computing will be held"
        # / "September 15 – September 18, 2026"
        i = home.find(r"The \d+\w* Allerton Conference on Communication, Control, and Computing will be held")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
        # Page title: "Allerton Conference | September 15-19, 2026 at Urbana, Illinois | …"
        t = home.find(r"Allerton Conference \| .+ at [^|]+ \| .+")
        if t is not None:
            out.set_location(re.search(r" at ([^|]+) \|", home.lines[t]).group(1), home, t)
        # "Key Information:" / "P" / "aper Submission" / "Opens: 05/01/26" / "Deadline: 06/15/26"
        k = home.find(r"Key Information:")
        j = home.find(r"Deadline: \d{2}/\d{2}/\d{2}", k, k + 6) if k is not None else None
        if j is None or "aper Submission" not in home.quote(k, j):
            out.miss("'Paper Submission … Deadline: mm/dd/yy' under 'Key Information:'", home)
        else:
            out.deadline("paper", home, j, j, label="Paper Submission Deadline", span_from=k)
