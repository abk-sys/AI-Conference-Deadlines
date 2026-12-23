"""KDD — official site: https://kdd<year>.kdd.org/"""
import re

from .base import Adapter, PageSpec


class KDDAdapter(Adapter):
    series = "kdd"
    acronym = "KDD"
    edition_pattern = r"^KDD (\d{4})$"

    def site_url(self, year):
        return f"https://kdd{year}.kdd.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("cfp", base + "research-track-call-for-papers/")]

    def extract(self, docs, year, out):
        home, cfp = docs["home"], docs["cfp"]
        # Hero: "ACM KDD 2027 | San Jose, United States" / "August 1–5, 2027"
        i = home.find(r"ACM KDD \d{4} \| .+")
        if i is not None:
            out.set_location(home.lines[i].split("|", 1)[1], home, i)
            out.set_dates(home.lines[i + 1], home, i, i + 1)
        # Research Track CFP lists each cycle as:
        #   "KDD 2027 Second Cycle are:" / "Abstract Deadline: <date>" / "Paper Deadline: <date>"
        found = False
        for h, line in enumerate(cfp.lines):
            m = re.fullmatch(r"KDD \d{4} (\w+ Cycle) are:", line)
            if not m:
                continue
            for kind, word in (("abstract", "Abstract"), ("paper", "Paper")):
                j = cfp.find(rf"{word} Deadline: .+", h, h + 4)
                if j is not None:
                    ok = out.deadline(kind, cfp, j, j, label=f"Research Track {m.group(1)}: {word} Deadline", span_from=h,
                                      track=f"Research Track, {m.group(1)}")
                    found = found or (ok and kind == "paper")
        if not found:
            out.miss("'KDD <year> <N> Cycle are:' block with a 'Paper Deadline:' line", cfp)
