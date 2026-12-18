"""CVPR — official site: https://cvpr.thecvf.com/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class CVPRAdapter(Adapter):
    series = "cvpr"
    acronym = "CVPR"
    edition_pattern = r"^CVPR (\d{4})$"
    BASE = "https://cvpr.thecvf.com"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "CVPR 2027" / "Seattle WA" / "June 20–24, 2027"
        i = home.find(rf"CVPR {year}")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 2], home, i, i + 2)
        top = deadline_table_start(dates)
        # Under "Paper Submissions": "Paper Registration Deadline", then "Submission Deadline".
        sec = dates.find(r"Paper Submissions?", top) or top
        out.labelled("paper", dates, r"Submission Deadline", 1, start=sec)
        out.labelled("abstract", dates, r"Paper Registration Deadline", 1, start=sec, required=False)
