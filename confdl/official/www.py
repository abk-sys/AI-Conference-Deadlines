"""The Web Conference (WWW) — official site: https://www<year>.thewebconf.org/"""
from .base import Adapter, PageSpec


class WWWAdapter(Adapter):
    series = "www"
    acronym = "WWW"
    edition_pattern = r"^The Web Conference (\d{4})\b"

    def site_url(self, year):
        return f"https://www{year}.thewebconf.org/"

    def pages(self, url, year):
        base = self.site_url(year)
        return [PageSpec("home", base), PageSpec("dates", base + "important-dates/")]

    def extract(self, docs, year, out):
        home, dates = docs["home"], docs["dates"]
        # "📅 May 12-14, 2027: Main conference" / "📍 Dublin Royal Convention Centre, Dublin, Ireland"
        i = home.find(r"📅 .+: Main conference")
        if i is not None:
            out.set_dates(home.lines[i].removeprefix("📅").rsplit(":", 1)[0], home, i)
            if home.lines[i + 1].startswith("📍"):
                out.set_location(home.lines[i + 1].removeprefix("📍"), home, i, i + 1)
        # "Research & Industry Track Papers": "<label>" / "<date>"
        top = dates.find(r"Research (& Industry )?Track Papers", dates.find(r"All deadlines are .*") or 0)
        if top is None:
            out.miss("section 'Research & Industry Track Papers'", dates)
            return
        out.labelled("paper", dates, r"Paper Submission", 1, start=top, stop=top + 6)
        out.labelled("abstract", dates, r"Abstract Submission", 1, start=top, stop=top + 6, required=False)
