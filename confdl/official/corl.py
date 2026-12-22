"""CoRL — official site: https://www.corl.org/ (same address every year)"""
import re

from .base import Adapter, Evidence, PageSpec


class CoRLAdapter(Adapter):
    series = "corl"
    acronym = "CoRL"
    edition_pattern = r"^CoRL (\d{4})$"

    def site_url(self, year):
        return "https://www.corl.org/"

    def pages(self, url, year):
        return [PageSpec("home", "https://www.corl.org/"),
                PageSpec("authors", "https://www.corl.org/contributions/instruction-for-authors")]

    def extract(self, docs, year, out):
        home, authors = docs["home"], docs["authors"]
        # Hero, split into fragments by the site builder:
        #   "Conference on Robot Learning" / "November 9-12" / ", 202" / "6" / "|" / "Austin" / "," / "Texas, US"
        i = home.find(r"Conference on Robot Learning")
        j = home.find(r"Welcome to CoRL \d{4}!", i or 0)
        if i is not None and j is not None and j - i <= 12:
            text = " ".join(home.lines[i + 1:j])
            text = re.sub(r"\s+,", ",", re.sub(r"\b(20\d) (\d)\b", r"\1\2", text))
            if text.count("|") == 1:
                when, where = text.split("|")
                out.set_dates(when, home, i, j - 1)
                out.set_location(where, home, i, j - 1)
            else:
                out.miss("'<dates> | <city>' banner", home)
        # "Key Dates": "Please note that the paper submission deadline is" / "Thursday (5/28) EOD".
        # The date is written as month/day; the year is the edition year shown on the same site.
        k = authors.find(r"Please note that the paper submission deadline is")
        if k is None:
            out.miss("paper deadline sentence under 'Key Dates'", authors)
        elif out.edition:
            out.deadline("paper", authors, k, k + 1, default_year=out.edition,
                         extra=Evidence(out.edition_evidence.url, out.edition_evidence.quote),
                         label="Paper submission deadline")
