"""COLT — official site: https://learningtheory.org/colt<year>/"""
from .base import Adapter, Evidence


class COLTAdapter(Adapter):
    series = "colt"
    acronym = "COLT"
    edition_pattern = r"^COLT (\d{4})$"

    def site_url(self, year):
        return f"https://learningtheory.org/colt{year}/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "Important Dates" / "All dates are in 2027." then rows of "<date>" / "<label>".
        y = home.find(r"All dates are in \d{4}\.")
        if y is None:
            out.miss("year statement 'All dates are in <year>.'", home)
            return
        dates_year = int(home.lines[y][-5:-1])
        year_ev = Evidence(home.url, home.quote(y, y))
        out.labelled("paper", home, r"Submission deadline", -1, start=y, default_year=dates_year, extra=year_ev)
        # Intro: "takes place" / "June 28 to July 2" / "in" / "Tokyo, JAPAN"
        i = home.find(r"takes place")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1, default_year=dates_year)
            if out.dates:
                out.dates.evidence.append(year_ev)
            out.set_location(home.lines[i + 3], home, i, i + 3)
