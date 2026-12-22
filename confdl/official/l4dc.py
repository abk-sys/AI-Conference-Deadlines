"""L4DC — official address https://l4dc.org/ redirects to each year's host site."""
from .base import Adapter


class L4DCAdapter(Adapter):
    series = "l4dc"
    acronym = "L4DC"
    edition_pattern = r"^L4DC (\d{4})$"

    def site_url(self, year):
        return "https://l4dc.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "9th Annual Learning for Dynamics & Control Conference" / "Stockholm, Sweden" / "June 16-18, 2027"
        i = home.find(r"\d+\w* Annual Learning for Dynamics & Control Conference")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 2], home, i, i + 2)
        # "Important Dates …": "Paper submission: Nov 13, 2026 (FIRM!!)" on one line
        out.labelled("paper", home, r"Paper submission: .+", 0, label="Paper submission")
