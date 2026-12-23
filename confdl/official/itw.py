"""ITW (IEEE Information Theory Workshop) — official site: https://<year>.ieee-itw.org/"""
import re

from .base import Adapter, PageSpec


class ITWAdapter(Adapter):
    series = "itw"
    acronym = "ITW"
    edition_pattern = r"^Welcome to the (\d{4}) IEEE Information Theory Workshop"

    def site_url(self, year):
        return f"https://{year}.ieee-itw.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("cfp", base + "call-papers")]

    def extract(self, docs, year, out):
        home, cfp = docs["home"], docs["cfp"]
        # "Welcome to the 2027 IEEE Information Theory Workshop (…). The ITW’27 will be held in Munich,
        #  Germany between April 05-08, 2027."
        i = home.find(rf"Welcome to the {year} IEEE Information Theory Workshop.*")
        if i is not None:
            m = re.search(r"will be held in (.+?) between ([A-Z][a-z]+ \d{1,2} ?[-–] ?\d{1,2}, \d{4})\.", home.lines[i])
            if m:
                out.set_location(m.group(1), home, i)
                out.set_dates(m.group(2), home, i)
        # CFP "Important dates": "Paper submission deadline:" / "<date>"
        top = cfp.find(r"Important dates") or 0
        out.labelled("paper", cfp, r"Paper submission deadline:", 1, start=top)
