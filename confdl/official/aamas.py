"""AAMAS — official site for 2027: https://warwick.ac.uk/fac/sci/dcs/aamas2027/

AAMAS is hosted by a different institution each year, so there is no address pattern;
next year's site has to be added under ``official_sites`` in config/sources.json.
"""
from .base import Adapter


class AAMASAdapter(Adapter):
    series = "aamas"
    acronym = "AAMAS"
    edition_pattern = r"^AAMAS (\d{4})$"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Side panel: "Date:" / "3–7 May 2027" / "Venue:" / "JW Marriott Hotel, Hanoi, Vietnam"
        i = home.find(r"Date:")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
        j = home.find(r"Venue:")
        if j is not None:
            out.set_location(home.lines[j + 1], home, j, j + 1)
        # "Important Dates" / "Main Track:" / "Abstract Deadline:" / date / "Paper Deadline:" / date
        top = home.find(r"Main Track:")
        if top is None:
            out.miss("'Main Track:' dates block", home)
            return
        out.labelled("paper", home, r"Paper Deadline:", 1, start=top, stop=top + 6)
        out.labelled("abstract", home, r"Abstract Deadline:", 1, start=top, stop=top + 6, required=False)
