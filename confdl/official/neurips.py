"""NeurIPS — official site: https://neurips.cc/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class NeurIPSAdapter(Adapter):
    series = "neurips"
    acronym = "NeurIPS"
    edition_pattern = r"^NeurIPS (\d{4})$"
    BASE = "https://neurips.cc"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "NeurIPS 2026" / full name / "Sydney" / ["(Main)"] / "Dec 6 - 12"
        i = home.find(rf"NeurIPS {year}")
        if i is not None:
            d = i + 4 if home.lines[i + 3].startswith("(") else i + 3
            out.set_location(home.lines[i + 2], home, i, i + 2)
            out.set_dates(home.lines[d], home, i, d, default_year=year)
        top = deadline_table_start(dates)
        sec = dates.find(r"Main Conference Paper Submission", top) or top
        out.labelled("paper", dates, r"Full Paper Submission Deadline", 1, start=sec)
        out.labelled("abstract", dates, r"(Paper )?Abstract Submission Deadline", 1, start=sec, required=False)
