"""EUSIPCO (European Signal Processing Conference) — each edition has its own host, e.g. eusipco2027.de"""
from .base import Adapter


class EUSIPCOAdapter(Adapter):
    series = "eusipco"
    acronym = "EUSIPCO"
    edition_pattern = r"^EUSIPCO (\d{4})$"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "Signal Processing Conference." / "August 30 – September 3, 2027" / "in Darmstadt, Germany"
        i = home.find(r"Signal Processing Conference\.")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
            if home.lines[i + 2].startswith("in "):
                out.set_location(home.lines[i + 2][3:], home, i, i + 2)
        # "Important Dates": the date line comes first, then its label.
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"Conference Paper Submission Deadline", -1, start=top)
