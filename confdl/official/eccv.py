"""ECCV — official site: https://eccv.ecva.net/"""
from .base import Adapter
from ._confsite import deadline_table_start, platform_pages


class ECCVAdapter(Adapter):
    series = "eccv"
    acronym = "ECCV"
    edition_pattern = r"European Conference on Computer Vision.*ECCV (\d{4})$"
    interval = 2            # held every second year
    BASE = "https://eccv.ecva.net"

    def site_url(self, year):
        return f"{self.BASE}/Conferences/{year}"

    def pages(self, url, year):
        return platform_pages(self.BASE, year)

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner: "The 19th European Conference on Computer Vision -- ECCV 2026"
        #         / "September 8 – 12th, 2026" / "in Malmö, Sweden"
        i = home.find(rf".*European Conference on Computer Vision.*ECCV {year}")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
            if home.lines[i + 2].lower().startswith("in "):
                out.set_location(home.lines[i + 2][3:], home, i, i + 2)
        top = deadline_table_start(dates)
        sec = dates.find(r"Paper Submissions?", top) or top
        out.labelled("paper", dates, r"Main Conference Submission Deadline", 1, start=sec)
        out.labelled("abstract", dates, r"Paper registration deadline", 1, start=sec, required=False)
