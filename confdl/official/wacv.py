"""WACV — official site: https://wacv.thecvf.com/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class WACVAdapter(Adapter):
    series = "wacv"
    acronym = "WACV"
    edition_pattern = r"Winter Conference on Applications of Computer Vision (\d{4})$"
    BASE = "https://wacv.thecvf.com"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "The IEEE/CVF Winter Conference on Applications of Computer Vision 2027"
        #         / "Disney Springs, Buena Vista, FL" / "Monday, Jan 4 through Friday, Jan 8, 2027"
        i = home.find(rf"The IEEE/CVF Winter Conference on Applications of Computer Vision {year}")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 2], home, i, i + 2)
        top = deadline_table_start(dates)
        # WACV runs two submission rounds, each with its own row.
        sec = dates.find(r"Paper Submission", top) or top
        r1 = out.labelled("paper", dates, r"Round 1 Paper Submission Deadline", 1, start=sec, track="Round 1")
        r2 = out.labelled("paper", dates, r"Round 2 Paper Submissions?( Deadline)?", 1, start=sec, required=False, track="Round 2")
        out.labelled("abstract", dates, r"Round 1 Paper Registration Deadline", 1, start=sec, required=False, track="Round 1")
        # "Round 2 New Paper Registration" / a one-line note / the date
        out.labelled("abstract", dates, r"Round 2 New Paper Registration", 2, start=sec, required=False, track="Round 2")
