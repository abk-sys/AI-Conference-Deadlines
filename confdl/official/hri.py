"""HRI — official site: https://humanrobotinteraction.org/<year>/"""
from .base import Adapter


class HRIAdapter(Adapter):
    series = "hri"
    acronym = "HRI"
    edition_pattern = r"^HRI (\d{4})$"

    def site_url(self, year):
        return f"https://humanrobotinteraction.org/{year}/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "Silicon Valley" / "March 8–12, 2027" / "Santa Clara, CA, USA"
        about = home.find(r"About HRI \d{4}") or 60
        i = home.find_range(0, about)
        if i is not None:
            out.set_dates(home.lines[i], home, i)
            out.set_location(home.lines[i + 1], home, i, i + 1)
        # "Important Dates" / "Full Papers": "<label>" / "<date>"
        top = home.find(r"Full Papers", home.find(r"Important Dates") or 0)
        if top is None:
            out.miss("'Full Papers' block under 'Important Dates'", home)
            return
        out.labelled("paper", home, r"Submission Deadline", 1, start=top, stop=top + 6)
        out.labelled("abstract", home, r"Abstract Submission Deadline", 1, start=top, stop=top + 6, required=False)
