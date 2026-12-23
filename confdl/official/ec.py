"""EC (ACM Conference on Economics and Computation) — https://ec<yy>.sigecom.org/"""
import re

from .base import Adapter


class ECAdapter(Adapter):
    series = "ec"
    acronym = "EC"
    edition_pattern = r"^Home - EC (\d{4})$"

    def site_url(self, year):
        return f"https://ec{year % 100:02d}.sigecom.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # "… (EC'27) will take place in Chicago, Illinois, between July 12-16, 2027."
        i = home.find(r".*ACM Conference on Economics and Computation \(EC.\d\d\) will take place in .*")
        if i is not None:
            m = re.search(r"will take place in (.+?),? between ([A-Z][a-z]+ \d{1,2} ?[-–] ?\d{1,2}, \d{4})\.", home.lines[i])
            if m:
                out.set_location(m.group(1), home, i)
                out.set_dates(m.group(2), home, i)
        # "Key Dates": the date line comes first, then its label.
        top = home.find(r"Key Dates") or 0
        out.labelled("paper", home, r"Paper and two-page summary submission deadline", -1, start=top)
