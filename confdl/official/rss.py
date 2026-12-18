"""RSS — official site: https://roboticsconference.org/"""
from .base import Adapter


class RSSAdapter(Adapter):
    series = "rss"
    acronym = "RSS"
    edition_pattern = r"^RSS (\d{4})$"

    def site_url(self, year):
        return f"https://roboticsconference.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Hero: "Robotics: Science and Systems" / "July 6–11, 2027" / "Athens, Greece"
        i = home.find(r"Robotics: Science and Systems")
        if i is not None:
            out.set_dates(home.lines[i + 1], home, i, i + 1)
            out.set_location(home.lines[i + 2], home, i, i + 2)
        # Timeline rows: "<date>" / "11:59pm" / "AoE" / "<label>"
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"Final paper submission deadline", -3, start=top)
        out.labelled("abstract", home, r"Extended Abstract submission deadline", -3, start=top, required=False)
