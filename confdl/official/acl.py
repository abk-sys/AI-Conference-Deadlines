"""ACL — official site: https://<year>.aclweb.org/"""
from .base import Adapter


class ACLAdapter(Adapter):
    series = "acl"
    acronym = "ACL"
    edition_pattern = r"ACL (\d{4})$"

    def site_url(self, year):
        return f"https://{year}.aclweb.org/"

    def extract(self, docs, year, out):
        home = docs["home"]
        # Welcome sentence: "... will take place in" / "Kyoto, Japan" / "from" / "August 17–22, 2027"
        i = home.find(r".*\(ACL \d{4}\) will take place in")
        if i is not None:
            out.set_location(home.lines[i + 1], home, i, i + 1)
            out.set_dates(home.lines[i + 3], home, i, i + 3)
        # "Important Dates" table: ACL papers are submitted through ACL Rolling Review.
        top = home.find(r"Important Dates") or 0
        out.labelled("paper", home, r"ARR submission deadline.*", 1, start=top)
