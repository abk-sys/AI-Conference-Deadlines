"""ICASSP — official site: https://<year>.ieeeicassp.org/"""
import re

from .base import Adapter, PageSpec


class ICASSPAdapter(Adapter):
    series = "icassp"
    acronym = "ICASSP"
    edition_pattern = r"^ICASSP (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.ieeeicassp.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "important-dates/")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # Banner line: "16-21 May 2027 TORONTO, CANADA"
        i = home.find(r"\d{1,2}\s*[-–]\s*\d{1,2} [A-Za-z]+ \d{4} .+")
        if i is not None:
            m = re.match(r"(.*?\d{4}) (.+)", home.lines[i])
            out.set_dates(m.group(1), home, i)
            out.set_location(m.group(2).title(), home, i)
        # Event cards: "23" / "Sep 2026" / "schedule" / "<time>" / "Full Paper Submission Deadline"
        j = dates.find(r"Full Paper Submission Deadline")
        if j is None:
            out.miss("paper deadline label 'Full Paper Submission Deadline'", dates)
        else:
            k = next((k for k in range(j - 1, max(j - 6, 0), -1)
                      if re.fullmatch(r"[A-Za-z]{3,9} \d{4}", dates.lines[k]) and dates.lines[k - 1].isdigit()), None)
            if k is None:
                out.miss("day / month-year lines above 'Full Paper Submission Deadline'", dates)
            else:
                out.deadline("paper", dates, j, (k - 1, k))
