"""ACC (American Control Conference) — official site: https://acc<year>.a2c2.org/"""
import re

from .base import Adapter


class ACCAdapter(Adapter):
    series = "acc"
    acronym = "ACC"
    edition_pattern = r"^ACC (\d{4})\b"

    def site_url(self, year):
        return f"https://acc{year}.a2c2.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Banner: "American Control Conference" / "July 7-9, 2027, Philadelphia, PA, USA"
        i = home.find(r"American Control Conference")
        if i is not None:
            m = re.fullmatch(r"([A-Z][a-z]+ \d{1,2} ?[-–] ?\d{1,2}, \d{4}), (.+)", home.lines[i + 1])
            if m:
                out.set_dates(m.group(1), home, i, i + 1)
                out.set_location(m.group(2), home, i, i + 1)
        # "Important Dates": weekday / date / label.  Papers can go in jointly with L-CSS or to ACC only.
        top = home.find(r"Important Dates", (i or 0) + 1) or 0
        out.labelled("paper", home, r"ACC Manuscript Submission", -1, start=top, track="ACC only")
        out.labelled("paper", home, r"Joint ACC \+ L-CSS Manuscript Submission", -1, start=top, required=False,
                     track="Joint with L-CSS")
