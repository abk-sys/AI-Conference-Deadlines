"""ccfddl (CCF-Deadlines) — community-maintained YAML files at github.com/ccfddl/ccf-deadlines.

One file per conference series, e.g. conference/AI/aaai.yml:

    confs:
      - year: 2027
        id: aaai27
        link: https://aaai.org/conference/aaai/aaai-27/
        timeline:
          - abstract_deadline: '2026-07-21 23:59:59'
            deadline: '2026-07-28 23:59:59'
            comment: 'Regular round'
        timezone: UTC-12
        date: February 16-23, 2027
        place: Montréal, Québec, Canada

The file is read line by line for exactly these keys, so every value comes with the verbatim
line it was read from.
"""
import datetime as dt
import re

from ..dates import parse_range

NAME = "ccfddl"
RAW = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/{ref}.yml"
HUMAN = "https://github.com/ccfddl/ccf-deadlines/blob/main/conference/{ref}.yml"
_STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2})(?: \d{2}:\d{2}(?::\d{2})?)?$")


def _value(line: str) -> str:
    return line.split(":", 1)[1].strip().strip("'\"")


def parse(text: str, year: int) -> dict | None:
    lines = [ln.rstrip() for ln in text.splitlines()]
    starts = [i for i, ln in enumerate(lines) if re.fullmatch(r"\s*- year: \d{4}", ln)]
    block = next((lines[i:(starts[k + 1] if k + 1 < len(starts) else len(lines))]
                  for k, i in enumerate(starts) if lines[i].strip() == f"- year: {year}"), None)
    if block is None:
        return None
    out = {"edition_quote": block[0].strip(), "deadlines": [], "location": None, "dates": None}
    entry = -1
    for raw in block[1:]:
        ln = raw.strip()
        if ln.startswith("- "):                      # a new timeline entry (one submission round)
            entry += 1
            ln = ln[2:].strip()
        key = ln.split(":", 1)[0]
        if key in ("abstract_deadline", "deadline"):
            m = _STAMP.match(_value(ln))
            if m:
                out["deadlines"].append({"kind": "abstract" if key == "abstract_deadline" else "paper", "entry": entry,
                                         "date": dt.date.fromisoformat(m.group(1)), "date_text": m.group(1), "quote": ln})
        elif key == "comment":
            for d in out["deadlines"]:
                if d["entry"] == entry:
                    d["comment"] = _value(ln)
        elif key == "place" and _value(ln):
            out["location"] = (_value(ln), ln)
        elif key == "date" and _value(ln):
            out["dates"] = (_value(ln), ln, parse_range(_value(ln), year))
    rounds = {d["entry"] for d in out["deadlines"]}
    for d in out["deadlines"]:
        d["track"] = d.get("comment", "") if len(rounds) > 1 else ""
        d["label"] = "Abstract deadline" if d["kind"] == "abstract" else "Paper deadline"
    return out if any(d["kind"] == "paper" for d in out["deadlines"]) else None


def lookup(ref: dict, series: str, year: int, client) -> dict | None:
    url = RAW.format(ref=ref["ref"])
    found = parse(client.get(url).html, year)
    if found:
        found.update(url=url, human_url=HUMAN.format(ref=ref["ref"]), name=NAME)
    return found
