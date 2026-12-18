"""AISTATS — official site: https://aistats.org/aistats<year>/"""
from .base import Adapter, PageSpec


class AISTATSAdapter(Adapter):
    series = "aistats"
    acronym = "AISTATS"
    edition_pattern = r"Artificial Intelligence and Statistics (\d{4})$"

    def site_url(self, year):
        return f"https://aistats.org/aistats{year}/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "dates.html")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # "... (AISTATS) will be held in 2027 in" / "Montréal, Canada"
        i = home.find(r".*\(AISTATS\) will be held in \d{4} in")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
        # Key Dates list: "<label>:" followed by the date on the next line.
        out.labelled("paper", dates, r"Paper submission deadline:", 1)
        out.labelled("abstract", dates, r"Abstract submission deadline:", 1, required=False)
        # "Conference dates:" / "May 3, 2027" / "-" / "May 6, 2027"
        j = dates.find(r"Conference dates:")
        if j is not None:
            out.set_dates(" ".join(dates.lines[j + 1:j + 4]), dates, j, j + 3)
