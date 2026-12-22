"""MICCAI — official site: https://conferences.miccai.org/<year>/en/"""
from .base import Adapter, PageSpec


class MICCAIAdapter(Adapter):
    series = "miccai"
    acronym = "MICCAI"
    edition_pattern = r"^MICCAI (\d{4}) \|"

    def site_url(self, year):
        return f"https://conferences.miccai.org/{year}/en/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "IMPORTANT-DATES.html")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Header: "... COMPUTER ASSISTED INTERVENTION" / "27 September - 01 October 2027"
        i = home.find(r"AND COMPUTER ASSISTED INTERVENTION")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
        # Welcome: "... (MICCAI 2027) will be held from" / dates / "at the" / "<venue> in <city>"
        j = home.find(r".*\(MICCAI \d{4}\) will be held from")
        if j is not None and home.lines[j + 2] == "at the":
            out.set_location(home.lines[j + 3], home, j, j + 3)
        # "MAIN CONFERENCE" cards: full date line / day / weekday / month / time / "<label>"
        top = dates.find(r"MAIN CONFERENCE") or 0
        out.labelled("paper", dates, r"Main Conference Paper Submission\b.*", -5, start=top)
        out.labelled("abstract", dates, r"Paper Abstract Registration\b.*", -5, start=top, required=False)
