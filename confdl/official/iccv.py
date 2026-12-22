"""ICCV — official site: https://iccv.thecvf.com/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class ICCVAdapter(Adapter):
    series = "iccv"
    acronym = "ICCV"
    edition_pattern = r"^ICCV (\d{4})$"
    interval = 2            # held every second year
    BASE = "https://iccv.thecvf.com"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "ICCV 2027" / full name / venue / "October 3–7, 2027"
        i = home.find(rf"ICCV {year}")
        if i is not None:
            out.set_location(home.lines[i + 2], home, i, i + 2)
            out.set_dates(home.lines[i + 3], home, i, i + 3)
        top = deadline_table_start(dates)
        # ICCV 2025 used "Submission and Supplementary Materials Deadline" under
        # "Main Conference Paper Submission"; the row appears once the call is published.
        sec = dates.find(r"Main Conference Paper Submission", top)
        if sec is None:
            out.miss("section 'Main Conference Paper Submission'", dates)
        else:
            out.labelled("paper", dates, r"(Paper )?Submission( and Supplementary Materials)? Deadline", 1, start=sec)
        if sec is not None:
            out.labelled("abstract", dates, r"Paper Registration Deadline", 1, start=sec, required=False)
