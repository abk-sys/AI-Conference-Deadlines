"""Write the machine-readable data files, the README sections and the website data."""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
from pathlib import Path

TABLE = ("<!-- CONFERENCES:START -->", "<!-- CONFERENCES:END -->")
TODO = ("<!-- TODO:START -->", "<!-- TODO:END -->")
AOE = dt.timezone(dt.timedelta(hours=-12))
CSV_FIELDS = ["id", "name", "track", "abstract_deadline", "deadline", "deadline_label", "rating", "keywords", "source",
              "location", "conference_dates",
              "conference_start", "conference_end", "website", "dates_url", "deadline_evidence",
              "location_evidence", "last_verified", "stale"]


def dump(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def md(text) -> str:
    text = str(text or "—").replace("\n", " ").replace("<", "&lt;")
    return re.sub(r"([|\[\]`*_])", r"\\\1", text)          # scraped text never becomes Markdown markup


def time_left(date: str, now: dt.datetime) -> str:
    end = dt.datetime.combine(dt.date.fromisoformat(date), dt.time(23, 59, 59), AOE)
    left = end - now
    if left.total_seconds() < 0:
        return "passed"
    return f"{left.days} d" if left.days else f"{left.seconds // 3600} h"


def entries(records: list[dict]) -> list[tuple[dict, dict]]:
    """One (record, round) pair per submission round, ordered by paper deadline."""
    out = [(r, rd) for r in records for rd in r["rounds"]]
    return sorted(out, key=lambda e: (e[1]["deadline"], e[0]["id"]))


def dots(rating) -> str:
    return "●" * rating + "○" * (5 - rating) if rating else "—"


def table(rows: list[tuple[dict, dict]], now: dt.datetime) -> str:
    out = ["| Conference | Standing | Areas | Abstract | Full paper | Time left | Location | Conference dates |",
           "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r, rd in rows:
        name = f"[{md(r['name'])}]({r['website']})" + (f" — {md(rd['track'])}" if rd["track"] else "") \
               + (f" *(unverified, via [{md(r['secondary']['name'])}]({r['secondary']['url']}))*"
                  if r.get("source") == "secondary" else "") + (" ⚠ stale" if r["stale"] else "")
        out.append(f"| {name} | {dots(r.get('rating'))} | {md(', '.join(r.get('keywords') or []))} | "
                   f"{rd['abstract_deadline'] or '—'} | [**{rd['deadline']}**]({r['dates_url']}) | "
                   f"{time_left(rd['deadline'], now)} | {md(r['location'])} | {md(r['conference_dates'])} |")
    return "\n".join(out)


def readme_table(records: list[dict], now: dt.datetime) -> str:
    rows = entries(records)
    upcoming = [e for e in rows if time_left(e[1]["deadline"], now) != "passed"]
    passed = [e for e in rows if time_left(e[1]["deadline"], now) == "passed"]
    out = [f"Last refresh: **{now.astimezone(dt.timezone.utc):%Y-%m-%d %H:%M} UTC** · "
           f"{len(upcoming)} upcoming · {len(passed)} passed", "",
           "Dates, locations and deadlines below were read from the official conference site; each paper deadline "
           "links to the page it came from, and the quoted source text is in `data/conferences.json`. A conference "
           "with several submission rounds has one row per round. Deadlines are dates as stated by the conference "
           "(most are end of day, Anywhere on Earth) — always confirm on the official page. *Standing* and *Areas* "
           "are editorial (`config/series.json`), not taken from any website. Rows marked *unverified* come from a "
           "secondary listing because the official site cannot be read automatically; they are replaced as soon as "
           "it can. **This table is produced by an automated collector, which can make mistakes: verify every date "
           "on the conference's own website.**", ""]
    out.append(table(upcoming, now) if upcoming else "_No upcoming deadlines are currently published._")
    if passed:
        out += ["", "<details>", "<summary>Passed deadlines</summary>", "", table(passed[::-1], now), "", "</details>"]
    return "\n".join(out)


def readme_todo(todos: list[dict], rollover: list[dict]) -> str:
    out = []
    src = [t for t in todos if t["scope"] == "source"]
    conf = [t for t in todos if t["scope"] == "conference"]
    if not todos:
        out.append("Nothing outstanding: every discovered conference was collected from its official site.")
    if src:
        out += ["### Directory sources needing parser or manual work", ""]
        out += [f"- **{md(t['id'])}** (`{t['kind']}`) — {md(t['reason'])}" for t in src] + [""]
    if conf:
        out += ["### Conferences not (fully) collected", "",
                "| Conference | Official site | Why | What is needed |", "| --- | --- | --- | --- |"]
        need = {
            "robots": "Cannot be automated without violating robots.txt; needs a permitted data source or site-owner permission.",
            "no-adapter": "Write an adapter in `confdl/official/` for this site.",
            "not-published": "Nothing — retried automatically on every run until the pages exist.",
            "edition": "Nothing — retried automatically until the site switches to this edition.",
            "no-deadline": "Usually nothing (deadline not announced yet). If it is announced, update the adapter's label.",
            "partial": "Update the adapter's location / dates rule for the current page layout.",
            "layout-changed": "Update the adapter for the new page layout.",
            "fetch": "Nothing if transient; investigate if it persists.",
        }
        for t in conf:
            out.append(f"| {md(t['id'])} | {t['url']} | {md(t['reason'])} | {need.get(t['kind'], 'Investigate.')} |")
        out.append("")
    pending = [r for r in rollover if r["status"] != "live"]
    if pending:
        out += ["<details>", "<summary>Next-year sites guessed but not live yet (informational)</summary>", "",
                "| Series | Year | Guessed URL | Result |", "| --- | --- | --- | --- |"]
        out += [f"| {r['series']} | {r['year']} | {r['url']} | {md(r['detail'])} |" for r in pending]
        out += ["", "</details>"]
    return "\n".join(out).rstrip()


def replace_block(text: str, markers: tuple[str, str], body: str) -> str:
    start, end = markers
    if start not in text or end not in text:
        raise ValueError(f"README is missing the {start} … {end} markers")
    return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: f"{start}\n\n{body}\n\n{end}", text, flags=re.S)


def to_csv(records: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r, rd in entries(records):
        loc = r["evidence"]["location"]
        paper = next(d for d in r["deadlines"] if d["kind"] == "paper" and d["date"] == rd["deadline"]
                     and d.get("track", "") == rd["track"])
        w.writerow(r | rd | {"keywords": "; ".join(r.get("keywords") or []),
                             "deadline_evidence": paper["evidence"][0]["quote"],
                             "location_evidence": loc[0]["quote"] if loc else ""})
    return buf.getvalue()


def enrich(records: list[dict], series: dict) -> None:
    """Add the derived submission rounds and the editorial series metadata to each record."""
    from .pipeline import rounds
    for r in records:
        r["rounds"] = rounds(r["deadlines"])
        r.setdefault("source", "official")
        meta = series.get(r["series"], {})
        r["rating"], r["keywords"] = meta.get("rating"), meta.get("keywords", [])
        r.pop("fits", None)


def write_all(root: Path, config: dict, result: dict, now: dt.datetime) -> None:
    stamp = now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        series = json.loads((root / "config/series.json").read_text(encoding="utf-8"))["series"]
    except (OSError, ValueError, KeyError):
        series = {}
    enrich(result["records"], series)
    conferences = {"schema_version": 2, "generated_at": stamp,
                   "note": "Deadlines, dates and locations are read from official conference pages; see each "
                           "record's evidence; records with source 'secondary' come from the third-party listing named in "
                           "'secondary' because the official site could not be read. 'rounds' is derived from 'deadlines'. 'rating' and 'keywords' are "
                           "editorial (config/series.json), not taken from any website.",
                   "series": series,
                   "conferences": result["records"]}
    dump(root / "data/conferences.json", conferences)
    (root / "data/conferences.csv").write_text(to_csv(result["records"]), encoding="utf-8", newline="\n")
    inventory = {
        "schema_version": 2, "generated_at": stamp,
        "note": "Generated inventory of official conference websites. Directory sources contribute only "
                "the id and URL; 'rollover' entries were guessed from the previous year's URL and confirmed live.",
        "directories": config.get("directories", []),
        "sites": result["sites"], "rollover_candidates": result["rollover"]}
    dump(root / "data/official_sites.json", inventory)
    todo = {"schema_version": 2, "generated_at": stamp, "todos": result["todos"]}
    dump(root / "data/todos.json", todo)
    readme = root / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = replace_block(text, TABLE, readme_table(result["records"], now))
    text = replace_block(text, TODO, readme_todo(result["todos"], result["rollover"]))
    readme.write_text(text, encoding="utf-8", newline="\n")
