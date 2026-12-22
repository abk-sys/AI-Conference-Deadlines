"""ICRA — official site: https://<year>.ieee-icra.org/"""
from .base import Adapter, PageSpec


class ICRAAdapter(Adapter):
    series = "icra"
    acronym = "ICRA"
    edition_pattern = r"IEEE ICRA (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.ieee-icra.org/"

    def pages(self, url, year):
        return [PageSpec("home", self.site_url(year))]

    def more_pages(self, docs, year):
        # The call's address changes with its status, so follow the "Call for Papers …" menu link.
        href = docs["home"].link(r"Call for Papers\b.*")
        return [PageSpec("cfp", href)] if href else []

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "📍 Coex, Seoul, South Korea" / "📅 May 24–28, 2027"
        i = home.find(r"📍 .+")
        if i is not None:
            out.set_location(home.lines[i].removeprefix("📍"), home, i)
            out.set_dates(home.lines[i + 1].removeprefix("📅"), home, i, i + 1)
        cfp = docs.get("cfp")
        if cfp is None:
            out.miss("'Call for Papers' menu link", home)
            return
        # "Important Dates": "Paper submission deadline:" / "September 16, 2026 (23:59 PST)"
        out.labelled("paper", cfp, r"Paper submission deadline:", 1)
