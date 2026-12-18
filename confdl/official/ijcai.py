"""IJCAI — official site: https://<year>.ijcai.org/"""
import re

from .base import Adapter


class IJCAIAdapter(Adapter):
    series = "ijcai"
    acronym = "IJCAI"
    edition_pattern = r"^Welcome to IJCAI (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.ijcai.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "IJCAI 2027 will take place in" / "Kyoto, Japan, from August 7 to 13, 2027"
        i = home.find(r"IJCAI \d{4} will take place in")
        if i is not None:
            m = re.fullmatch(r"(.+?), from (.+\d{4})", home.lines[i + 1])
            if m:
                out.set_location(m.group(1), home, i, i + 1)
                out.set_dates(m.group(2), home, i, i + 1)
            else:
                out.miss("'<city>, from <dates>' sentence", home)
        # "Main Track dates": "<label>:" followed by the date.
        top = home.find(r"Main Track dates") or 0
        out.labelled("paper", home, r"Full paper submission deadline:", 1, start=top)
        out.labelled("abstract", home, r"Abstract submission deadline:", 1, start=top, required=False)
