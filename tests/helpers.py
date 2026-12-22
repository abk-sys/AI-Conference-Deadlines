import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from confdl.http import CrawlRefused, FetchError, Page   # noqa: E402
from confdl.official.base import Doc                     # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(slug: str) -> dict:
    return json.loads((FIXTURES / f"{slug}.json").read_text(encoding="utf-8"))


def fixture_docs(slug: str) -> dict:
    return {role: Doc(p["url"], p["lines"], p.get("links", [])) for role, p in fixture(slug)["pages"].items()}


def as_html(lines, links=()) -> str:
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")   # noqa: E731
    anchors = "".join(f'<a href="{href}">{esc(text)}</a>' for text, href in links)
    return "<html><body>" + "".join(f"<p>{esc(ln)}</p>" for ln in lines) + anchors + "</body></html>"


class FakeClient:
    """Serves canned pages; anything else is a 404.  ``refuse`` maps URL prefixes to robots reasons."""

    def __init__(self, pages=None, refuse=None):
        self.pages = dict(pages or {})
        self.refuse = dict(refuse or {})
        self.requested = []
        self.request_count = 0

    def add_fixture(self, slug):
        for p in fixture(slug)["pages"].values():
            self.pages[p["url"]] = as_html(p["lines"], p.get("links", []))
        return self

    def check(self, url):
        for prefix, reason in self.refuse.items():
            if url.startswith(prefix):
                raise CrawlRefused(reason)
        return 0.0

    def get(self, url):
        self.check(url)
        self.requested.append(url)
        if url not in self.pages:
            raise FetchError(f"HTTP 404 for {url}")
        return Page(url, url, 200, self.pages[url])
