"""FAccT — official site: https://facctconference.org/"""
from .base import Adapter, PageSpec


class FAccTAdapter(Adapter):
    series = "facct"
    acronym = "FAccT"
    edition_pattern = r"^FAccT (\d{4})$"

    def site_url(self, year):
        return f"https://facctconference.org/"

    def pages(self, url, year):
        return [PageSpec("home", "https://facctconference.org/"),
                PageSpec("cfp", f"https://facctconference.org/{year}/cfp.html")]

    def extract(self, docs, year, out):
        home, cfp = docs["home"], docs["cfp"]
        # Hero: "FAccT 2027" / "June 21–24, 2027" / "Hilton Porto Gaia, Vila Nova de Gaia, Portugal"
        i = home.find(rf"FAccT {year}")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
            out.set_location(home.lines[i + 2], home, i, i + 2)
        # Call for Papers "Key Dates": "<label>:" followed by the date.
        top = cfp.find(r"Key Dates") or 0
        out.labelled("paper", cfp, r"Paper submission deadline:", 1, start=top)
        out.labelled("abstract", cfp, r"Abstract submission deadline:", 1, start=top, required=False)
