"""IEEE INFOCOM — official site: https://infocom<year>.ieee-infocom.org/"""
from .base import Adapter


class INFOCOMAdapter(Adapter):
    series = "infocom"
    acronym = "INFOCOM"
    edition_pattern = r"^IEEE INFOCOM (\d{4})$"

    def site_url(self, year):
        return f"https://infocom{year}.ieee-infocom.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "IEEE INFOCOM 2027" / "Honolulu, HI, USA" / "24 - 27 May 2027"
        i = next((k for k in range(len(home.lines) - 2) if home.lines[k] == f"IEEE INFOCOM {year}"
                  and home.lines[k + 1] != home.lines[k]), None)
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 2], home, i, i + 2)
        # "Important Dates": the date line comes first, then its label.
        top = home.find(r"Important Dates", (i or 0) + 1) or 0
        out.labelled("paper", home, r"Paper Submission Deadline", -1, start=top)
        out.labelled("abstract", home, r"Abstract Submission Deadline", -1, start=top, required=False)
