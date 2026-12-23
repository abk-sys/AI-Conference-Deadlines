"""ISMP (International Symposium on Mathematical Programming, every three years) — own host per edition."""
import re

from .base import Adapter


class ISMPAdapter(Adapter):
    series = "ismp"
    acronym = "ISMP"
    edition_pattern = r"^ISMP (\d{4}) \|"
    interval = 3

    def extract(self, docs, year, out):
        home = docs["home"]
        # "The 26th International Symposium on Mathematical Programming will be held in Amsterdam,
        #  The Netherlands, from July 25th through July 30th, 2027. …"
        i = home.find(r"The \d+\w* International Symposium on Mathematical Programming will be held in .*")
        if i is not None:
            m = re.search(r"will be held in (.+?), from (.+?\d{4})\.", home.lines[i])
            if m:
                out.set_location(m.group(1), home, i)
                out.set_dates(m.group(2), home, i)
        # "Important dates": the date line comes first, then its label.  ISMP takes talk abstracts, not papers.
        top = home.find(r"Important dates") or 0
        out.labelled("paper", home, r"Submission deadline contributed talks", -1, start=top,
                     track="Contributed talks (abstract only)")
