"""ECAI — official site: https://ecai<year>.org/"""
from .base import Adapter


class ECAIAdapter(Adapter):
    series = "ecai"
    acronym = "ECAI"
    edition_pattern = r"^ECAI (\d{4})"

    def site_url(self, year):
        return f"https://ecai{year}.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "2–7 October 2027" / "Athens, Greece"
        i = home.find_range(0, 15)
        if i is not None:
            out.set_dates(home.lines[i], home, i)
            out.set_location(home.lines[i + 1], home, i, i + 1)
        # Timeline cards: day / month / "<label>" / "Friday, 30 April 2027"
        top = home.find(r"Submission timeline") or 0
        out.labelled("paper", home, r"Main Track full paper submission", 1, start=top)
        out.labelled("abstract", home, r"Main Track abstract submission", 1, start=top, required=False)
