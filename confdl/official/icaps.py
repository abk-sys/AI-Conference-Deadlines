"""ICAPS — official site: https://icaps<yy>.icaps-conference.org/"""
from .base import Adapter


class ICAPSAdapter(Adapter):
    series = "icaps"
    acronym = "ICAPS"
    edition_pattern = r"^ICAPS (\d{4})$"

    def site_url(self, year):
        return f"https://icaps{year % 100:02d}.icaps-conference.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Header: "ICAPS 2027" / two title lines / "Columbia, SC, USA" / "From June 27, 2027 to July 2, 2027"
        i = home.find(r"From .+ to .+\d{4}", 0, 12)
        if i is not None:
            out.set_location(home.lines[i - 1], home, i - 1, i)
            out.set_dates(home.lines[i].removeprefix("From "), home, i)
        # "IMPORTANT DATES": "<date>" / "<label>"
        top = home.find(r"IMPORTANT DATES") or 0
        out.labelled("paper", home, r"Paper submission deadline", -1, start=top)
        out.labelled("abstract", home, r"Abstract submission deadline", -1, start=top, required=False)
