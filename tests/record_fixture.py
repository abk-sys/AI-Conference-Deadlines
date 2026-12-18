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
from confdl.official.base import html_lines        # noqa: E402


def main(slug: str, url: str) -> None:
    series, year = split_slug(slug)
    client = PoliteClient()
    pages = {}
    for spec in ADAPTERS[series].pages(url, year):
        pages[spec.role] = {"url": spec.url, "lines": html_lines(client.get(spec.url).html)}
    out = Path(__file__).parent / "fixtures" / f"{slug}.json"
    out.write_text(json.dumps({"id": slug, "url": url, "pages": pages}, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main(*sys.argv[1:3])
