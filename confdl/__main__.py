"""Command line: ``python -m confdl update`` refreshes data/, docs/data/ and README.md."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

from .http import USER_AGENT, PoliteClient
from .pipeline import run
from .render import write_all

ROOT = Path(__file__).resolve().parent.parent


def load(path: Path, key: str) -> list:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get(key, [])
    except (OSError, ValueError):
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="confdl")
    ap.add_argument("command", choices=["update"])
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    root = args.root
    config = json.loads((root / "config/sources.json").read_text(encoding="utf-8"))
    client = PoliteClient(user_agent=os.environ.get("CONFDL_USER_AGENT", USER_AGENT))
    now = dt.datetime.now(dt.timezone.utc)
    result = run(config, load(root / "data/official_sites.json", "sites"),
                 load(root / "data/conferences.json", "conferences"), client, now.date())
    if not result["sites"]:
        print("No official sites known and none discovered; leaving existing files untouched.", file=sys.stderr)
        return 1
    write_all(root, config, result, now)
    print(f"{len(result['sites'])} official sites · {len(result['records'])} conferences published · "
          f"{len(result['todos'])} TODO · {client.request_count} HTTP requests")
    for t in result["todos"]:
        print(f"  TODO [{t['kind']}] {t['id']}: {t['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
