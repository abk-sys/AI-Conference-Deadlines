"""Record the text of an official site's pages as an offline test fixture.

    python tests/record_fixture.py icml-2027 https://icml.cc/

Fetches (politely) exactly the pages the series' adapter reads and stores their visible
text lines in tests/fixtures/<id>.json.  Then add the values you have checked by eye on
the official pages to tests/expected.json.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from confdl.discovery import split_slug            # noqa: E402
from confdl.http import PoliteClient               # noqa: E402
from confdl.official import ADAPTERS               # noqa: E402
from confdl.official.base import Doc               # noqa: E402


def main(slug: str, url: str) -> None:
    series, year = split_slug(slug)
    client = PoliteClient()
    adapter, pages, docs = ADAPTERS[series], {}, {}

    def grab(spec):
        html = client.get(spec.url).html
        docs[spec.role] = Doc.from_html(spec.url, html)
        pages[spec.role] = {"url": spec.url, "lines": docs[spec.role].lines}

    for spec in adapter.pages(url, year):
        grab(spec)
    extra = adapter.more_pages(docs, year)
    if extra:      # keep only the links the adapter follows
        wanted = {s.url for s in extra}
        pages["home"]["links"] = [ln for ln in docs["home"].links if ln[1] in wanted]
    for spec in extra:
        grab(spec)
    out = Path(__file__).parent / "fixtures" / f"{slug}.json"
    out.write_text(json.dumps({"id": slug, "url": url, "pages": pages}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main(*sys.argv[1:3])
