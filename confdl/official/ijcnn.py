"""IJCNN — official site: https://ijcnn.org/<year>"""
from .base import Adapter


class IJCNNAdapter(Adapter):
    series = "ijcnn"
    acronym = "IJCNN"
    edition_pattern = r"^IJCNN (\d{4})$"

    def site_url(self, year):
        return f"https://ijcnn.org/{year}"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Banner line: "June 14 - 18, 2027 | Cape Town, South Africa"
        i = home.find(r"[^|]+\d{4} \| [^|]+")
        if i is not None:
            when, loc = (x.strip() for x in home.lines[i].split("|"))
            out.set_dates(when, home, i)
            out.set_location(loc, home, i)
        # "Important Dates & Deadlines": "Jan 31, 2027" / "Regular Papers Deadline"
        top = home.find(r"Important Dates & Deadlines") or 0
        out.labelled("paper", home, r"Regular Papers Deadline( \(EXTENDED\))?", -1, start=top)
