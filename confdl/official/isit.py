"""ISIT (IEEE International Symposium on Information Theory) — https://<year>.ieee-isit.org/"""
import re

from .base import Adapter
from ..dates import parse_date


class ISITAdapter(Adapter):
    series = "isit"
    acronym = "ISIT"
    edition_pattern = r"\| ISIT (\d{4}) \|"

    def site_url(self, year):
        return f"https://{year}.ieee-isit.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "… (ISIT 2027) that will be held in person from June 27 to July 2 in Sorrento, Italy."
        i = home.find(rf".*\(ISIT {year}\) that will be held .*")
        if i is not None:
            m = re.search(r"held (?:in person )?from (.+?) in ([^.]+)\.", home.lines[i])
            if m:
                out.set_dates(m.group(1), home, i, default_year=year)
                out.set_location(m.group(2), home, i)
        # "Paper submission deadline:" / "<date>" [/ "<extended date>"]: when the deadline was moved,
        # the old date stays (struck through) and the new one follows; the last date line is the current one.
        j = home.find(r"Paper submission deadline:")
        if j is None:
            return out.miss("paper deadline label 'Paper submission deadline:'", home)
        k = j + 1
        while k + 1 < len(home.lines) and not home.lines[k + 1].endswith(":") and parse_date(home.lines[k + 1]):
            k += 1
        out.deadline("paper", home, j, k)
