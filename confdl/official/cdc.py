"""CDC (IEEE Conference on Decision and Control) — official site: https://cdc<year>.ieeecss.org/"""
from .base import Adapter


class CDCAdapter(Adapter):
    series = "cdc"
    acronym = "CDC"
    edition_pattern = r"^CDC (\d{4})$"

    def site_url(self, year):
        return f"https://cdc{year}.ieeecss.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Banner: "December 14 - 17, 2027 | Lisboa, Portugal"
        i = home.find(r"[A-Z][a-z]+ \d{1,2} ?[-–] ?\d{1,2}, \d{4} \| .+")
        if i is not None:
            when, where = home.lines[i].split("|", 1)
            out.set_dates(when, home, i)
            out.set_location(where, home, i)
        # "Important Dates & Deadlines": label line, then the date on the next line.  Papers can go in
        # jointly with the L-CSS journal (earlier date) or to the conference only.
        top = home.find(r"Important Dates & Deadlines") or 0
        out.labelled("paper", home, r"Initial Submissions \(CDC only\)", 1, start=top, track="CDC only")
        out.labelled("paper", home, r"Initial Submissions \(L-CSS \+ CDC\)", 1, start=top, required=False,
                     track="Joint with L-CSS")
