"""The update pipeline: discover official sites -> roll over years -> collect -> verify."""
from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from .dates import parse_date
from .discovery import DISCOVERY_ADAPTERS, split_slug
from .http import CrawlRefused, FetchError, Unreachable
from .official import ADAPTERS
from .official.base import MAX_PAGES, Doc, Extraction, norm
from .rollover import interval, probe
from .secondary import SECONDARY

KEEP_PAST_YEARS = 1      # drop inventory entries older than (current year - this)
STALE_DAYS = 21          # how long a record survives transient fetch failures


# --------------------------------------------------------------------------
# 1. inventory of official (Type B) sites
# --------------------------------------------------------------------------
def build_inventory(config: dict, previous: list[dict], client, today: dt.date):
    """Merge directory discoveries and manual entries into the stored inventory."""
    sites = {s["id"]: dict(s) for s in previous}
    todos: list[dict] = []
    stamp = today.isoformat()

    def upsert(slug, url, origin, via):
        parsed = split_slug(slug)
        if not parsed:
            todos.append({"scope": "source", "id": slug, "kind": "bad-id",
                          "reason": f"identifier {slug!r} is not of the form <series>-<year>"})
            return
        cur = sites.get(slug)
        if cur and cur["url"] != url and cur["origin"] == "manual" and origin != "manual":
            url, origin = cur["url"], "manual"          # a manual entry always wins
        entry = sites.setdefault(slug, {"id": slug, "first_seen": stamp, "discovered_via": []})
        entry.update(series=parsed[0], year=parsed[1], url=url, origin=origin, last_seen=stamp)
        if via and via not in entry["discovered_via"]:
            entry["discovered_via"].append(via)

    for src in config.get("directories", []):
        if not src.get("enabled", True):
            continue
        adapter = DISCOVERY_ADAPTERS.get(src.get("adapter"))
        if adapter is None:
            todos.append({"scope": "source", "id": src["id"], "kind": "no-discovery-adapter", "url": src["url"],
                          "reason": f"no discovery adapter named {src.get('adapter')!r}; write "
                                    f"confdl/discovery/<name>.py and register it"})
            continue
        try:
            result = adapter(src, client)
        except (FetchError, ValueError, KeyError) as exc:
            todos.append({"scope": "source", "id": src["id"], "kind": "discovery-failed", "url": src["url"],
                          "reason": f"directory could not be parsed reliably ({exc}); "
                                    f"previously discovered sites were kept, nothing was guessed"})
            continue
        for d in result.sites:
            upsert(d.slug, d.url, "directory", {"source": src["id"], "reference_url": d.reference_url})
        for problem in result.problems:
            todos.append({"scope": "source", "id": src["id"], "kind": "discovery-entry", "url": src["url"],
                          "reason": problem})

    for manual in config.get("official_sites", []):
        upsert(manual["id"], manual["url"], "manual", {"source": "config/sources.json"})

    for slug in [k for k, s in sites.items() if s["year"] < today.year - KEEP_PAST_YEARS]:
        del sites[slug]
    return sites, todos


def roll_over(sites: dict[str, dict], client, today: dt.date) -> list[dict]:
    """Probe the next-year site of the newest *published* edition of every series."""
    newest: dict[str, dict] = {}
    for s in sites.values():
        if s.get("status") == "not-published":
            continue                      # that edition's own site is not up yet
        if s["series"] not in newest or s["year"] > newest[s["series"]]["year"]:
            newest[s["series"]] = s
    targets = [s for s in newest.values()
               if s["year"] <= today.year + 1 and f"{s['series']}-{s['year'] + interval(s['series'])}" not in sites]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda s: probe(s["series"], s["year"], s["url"], client), targets))
    stamp, added = today.isoformat(), []
    for src, res in zip(targets, results):
        res["checked"] = stamp
        if res["status"] == "live":
            slug = f"{res['series']}-{res['year']}"
            sites[slug] = {"id": slug, "first_seen": stamp, "discovered_via": [], "series": res["series"],
                           "year": res["year"], "url": res["url"], "origin": "rollover",
                           "last_seen": stamp, "guessed_from": src["id"]}
            added.append(sites[slug])
    return sorted(results, key=lambda r: (r["series"], r["year"])), added


# --------------------------------------------------------------------------
# 2. collection from one official site
# --------------------------------------------------------------------------
def verify(ext: Extraction, docs: dict[str, Doc]) -> list[str]:
    """Independent check that every fact is backed by text really present on a fetched
    official page.  Facts that fail are removed; the reasons are returned."""
    by_url = {d.url: d.text for d in docs.values()}
    problems = []

    def backed(evs) -> bool:
        return bool(evs) and all(e.url in by_url and norm(e.quote) and norm(e.quote) in by_url[e.url] for e in evs)

    good = []
    for d in ext.deadlines:
        if not backed(d.evidence):
            problems.append(f"evidence for {d.label!r} is not present in the fetched page")
        elif d.date_text not in d.evidence[0].quote or parse_date(d.date_text, d.default_year) != d.date:
            problems.append(f"date {d.date} for {d.label!r} does not follow from its evidence")
        elif d.default_year and len(d.evidence) < 2:
            problems.append(f"year of {d.label!r} is not stated in evidence")
        else:
            good.append(d)
    ext.deadlines = good
    for name in ("location", "dates"):
        fact = getattr(ext, name)
        if fact and not backed(fact.evidence):
            problems.append(f"evidence for {name} is not present in the fetched page")
            setattr(ext, name, None)
            if name == "dates":
                ext.start = ext.end = None
    if ext.edition_evidence and not backed([ext.edition_evidence]):
        problems.append("evidence for the edition year is not present in the fetched page")
        ext.edition = None
    return problems


def rounds(deadlines: list[dict]) -> list[dict]:
    """Submission rounds of one edition: one entry per track / cycle that has a paper deadline,
    each with its own abstract deadline when the site states one.  A conference with a single
    call has exactly one round."""
    out = []
    for track in dict.fromkeys(d.get("track", "") for d in deadlines):
        mine = [d for d in deadlines if d.get("track", "") == track]
        papers = [d for d in mine if d["kind"] == "paper"]
        if not papers:
            continue
        paper = max(papers, key=lambda d: d["date"])
        abstracts = [d for d in mine if d["kind"] == "abstract" and d["date"] <= paper["date"]]
        abstract = max(abstracts, key=lambda d: d["date"]) if abstracts else None
        out.append({"track": track,
                    "abstract_deadline": abstract["date"] if abstract else None,
                    "abstract_label": abstract["label"] if abstract else None,
                    "deadline": paper["date"], "deadline_label": paper["label"]})
    return sorted(out, key=lambda r: r["deadline"])


def unsafe_urls(record: dict) -> list[str]:
    """Addresses in a record that are not plain http(s) web addresses.  Such a record is not
    published: everything the website turns into a link has to be an ordinary web link."""
    urls = [record["website"], record["dates_url"], *record.get("official_pages", [])]
    if record.get("secondary"):
        urls.append(record["secondary"]["url"])
    return [u for u in urls if not isinstance(u, str) or urlsplit(u).scheme not in ("http", "https") or not urlsplit(u).netloc]


def _todo(site, kind, reason):
    return {"scope": "conference", "id": site["id"], "kind": kind, "url": site["url"], "reason": reason}


def collect_site(site: dict, client, today: dt.date):
    """Return ``(record | None, todo | None, transient)`` for one official site."""
    adapter = ADAPTERS.get(site["series"])
    try:
        client.check(site["url"])
    except Unreachable as exc:
        return None, _todo(site, "fetch", f"official site could not be reached ({exc})"), True
    except CrawlRefused as exc:
        return None, _todo(site, "robots", f"not crawled: {exc}. robots.txt is never bypassed; "
                           f"this conference needs data entered by other permitted means"), False
    if adapter is None:
        return None, _todo(site, "no-adapter",
                           f"no official-site adapter for series {site['series']!r} yet; add "
                           f"confdl/official/{site['series'].replace('-', '_')}.py written against this site's pages"), False
    specs = adapter.pages(site["url"], site["year"])[:MAX_PAGES]
    hosts = {urlsplit(site["url"]).netloc.removeprefix("www.")} | \
            {urlsplit(adapter.site_url(site["year"]) or site["url"]).netloc.removeprefix("www.")}
    docs: dict[str, Doc] = {}
    queue, followed = list(specs), False
    while queue:
        spec = queue.pop(0)
        if urlsplit(spec.url).netloc.removeprefix("www.") not in hosts:
            return None, _todo(site, "adapter-bug", f"adapter requested off-site page {spec.url}"), False
        try:
            page = client.get(spec.url)
        except CrawlRefused as exc:
            return None, _todo(site, "robots", f"not crawled: {exc} ({spec.url}). robots.txt is never bypassed"), False
        except FetchError as exc:
            if spec.required:
                gone = "HTTP 404" in str(exc) or "HTTP 410" in str(exc)
                why = (f"the {site['year']} {spec.role} page is not published yet ({exc})" if gone
                       else f"{spec.role} page could not be fetched ({exc})")
                return None, _todo(site, "not-published" if gone else "fetch", why), not gone
            if not queue and not followed:
                followed = True
                queue = adapter.more_pages(docs, site["year"])[:MAX_PAGES - len(docs)]
            continue
        docs[spec.role] = Doc.from_html(spec.url, page.html)
        if not queue and not followed:      # pages only reachable through a link on a fetched page
            followed = True
            queue = adapter.more_pages(docs, site["year"])[:MAX_PAGES - len(docs)]

    try:
        ext = adapter.run(docs, site["year"])
    except (IndexError, KeyError, AttributeError, ValueError) as exc:
        return None, _todo(site, "layout-changed", f"adapter failed on the current page layout "
                           f"({type(exc).__name__}: {exc}); the adapter needs updating"), False
    problems = verify(ext, docs)
    if ext.edition != site["year"]:
        shown = f"shows the {ext.edition} edition" if ext.edition else "does not show an edition year the adapter recognises"
        return None, _todo(site, "edition", f"{docs['home'].url} {shown}, expected {site['year']}; "
                           f"the {site['year']} site is probably not published at this address yet"), False
    papers = sorted((d for d in ext.deadlines if d.kind == "paper"), key=lambda d: d.date)
    if not papers:
        detail = "; ".join(ext.notes + problems) or "no paper deadline row"
        return None, _todo(site, "no-deadline", f"official pages do not (yet) state a paper deadline "
                           f"in the place this adapter reads: {detail}"), False
    upcoming = [d for d in papers if d.date >= today]
    primary = upcoming[0] if upcoming else papers[-1]
    abstracts = [d for d in ext.deadlines if d.kind == "abstract" and d.date <= primary.date]
    abstract = max(abstracts, key=lambda d: d.date) if abstracts else None
    record = {
        "id": site["id"], "series": site["series"], "year": site["year"],
        "name": f"{adapter.acronym} {site['year']}",
        "website": site["url"],
        "dates_url": ext.dates_url,
        "deadline": primary.date.isoformat(),
        "deadline_label": primary.label,
        "abstract_deadline": abstract.date.isoformat() if abstract else None,
        "deadlines": [d.as_dict() for d in sorted(ext.deadlines, key=lambda d: d.date)],
        "rounds": rounds([d.as_dict() for d in ext.deadlines]),
        "location": ext.location.value if ext.location else None,
        "conference_dates": ext.dates.value if ext.dates else None,
        "conference_start": ext.start.isoformat() if ext.start else None,
        "conference_end": ext.end.isoformat() if ext.end else None,
        "evidence": {
            "edition": ext.edition_evidence.as_dict(),
            "location": [e.as_dict() for e in ext.location.evidence] if ext.location else [],
            "conference_dates": [e.as_dict() for e in ext.dates.evidence] if ext.dates else [],
        },
        "official_pages": [d.url for d in docs.values()],
        "source": "official",
        "origin": site["origin"],
        "last_verified": today.isoformat(),
        "stale": False,
    }
    missing = [n for n, v in (("location", ext.location), ("conference dates", ext.dates)) if not v]
    todo = None
    if missing:
        todo = _todo(site, "partial", f"published without {' and '.join(missing)}: "
                     + ("; ".join(n for n in ext.notes + problems) or "not found where the adapter reads them"))
    return record, todo, False


def secondary_record(site: dict, config: dict, client, today: dt.date) -> dict | None:
    """Record for ``site`` from the secondary source configured for its series, or ``None``.
    Only called when the official site gave no record."""
    ref = config.get("secondary", {}).get(site["series"])
    source = SECONDARY.get((ref or {}).get("source"))
    if source is None:
        return None
    try:
        found = source.lookup(ref, site["series"], site["year"], client)
    except FetchError:
        return None
    if not found:
        return None
    ev = lambda quote: [{"url": found["url"], "quote": quote}]      # noqa: E731
    deadlines = sorted(({"kind": d["kind"], "track": d["track"], "label": d["label"], "date": d["date"].isoformat(),
                         "date_text": d["date_text"], "evidence": ev(d["quote"])} for d in found["deadlines"]),
                       key=lambda d: d["date"])
    rds = rounds(deadlines)
    last = rds[-1]
    dates = found["dates"]
    name = ADAPTERS[site["series"]].acronym if site["series"] in ADAPTERS else site["series"].upper()
    return {
        "id": site["id"], "series": site["series"], "year": site["year"], "name": f"{name} {site['year']}",
        "website": site["url"], "dates_url": found["human_url"],
        "deadline": last["deadline"], "deadline_label": last["deadline_label"],
        "abstract_deadline": last["abstract_deadline"],
        "deadlines": deadlines, "rounds": rds,
        "location": found["location"][0] if found["location"] else None,
        "conference_dates": dates[0] if dates else None,
        "conference_start": dates[2][0].isoformat() if dates and dates[2] else None,
        "conference_end": dates[2][1].isoformat() if dates and dates[2] else None,
        "evidence": {"edition": ev(found["edition_quote"])[0],
                     "location": ev(found["location"][1]) if found["location"] else [],
                     "conference_dates": ev(dates[1]) if dates else []},
        "official_pages": [],
        "source": "secondary",
        "secondary": {"id": ref["source"], "name": found["name"], "url": found["human_url"]},
        "origin": site["origin"], "last_verified": today.isoformat(), "stale": False,
    }


# --------------------------------------------------------------------------
# 3. whole run
# --------------------------------------------------------------------------
def run(config: dict, prev_inventory: list[dict], prev_records: list[dict], client, today: dt.date) -> dict:
    sites, todos = build_inventory(config, prev_inventory, client, today)

    def collect_one(site):
        record, todo, transient = collect_site(site, client, today)
        if record is None:
            record = secondary_record(site, config, client, today)
            if record and todo:
                todo["secondary"] = record["secondary"]["id"]
                todo["reason"] += f" Meanwhile its dates are shown from a secondary source ({record['secondary']['name']})."
        return record, todo, transient

    def status(record, todo):
        return ("collected" if record.get("source", "official") == "official" else "secondary") if record else todo["kind"]

    def collect(batch):
        with ThreadPoolExecutor(8) as pool:
            return list(zip(batch, pool.map(collect_one, batch)))

    results = collect(sorted(sites.values(), key=lambda s: s["id"]))
    for site, (record, todo, _) in results:
        site["status"] = status(record, todo)
    rollover = []
    if config.get("rollover", {}).get("enabled", True):
        rollover, added = roll_over(sites, client, today)
        more = collect(added)
        for site, (record, todo, _) in more:
            site["status"] = status(record, todo)
        results += more
        # A next edition whose official site is not readable yet may already be in a secondary source.
        stamp = today.isoformat()
        for res in rollover:
            slug = f"{res['series']}-{res['year']}"
            if res["status"] == "live" or slug in sites or res["series"] not in config.get("secondary", {}):
                continue
            site = {"id": slug, "first_seen": stamp, "discovered_via": [], "series": res["series"], "year": res["year"],
                    "url": res["url"], "origin": "rollover", "last_seen": stamp, "guessed_from": res.get("guessed_from")}
            record = secondary_record(site, config, client, today)
            if record:
                site["status"] = "secondary"
                sites[slug] = site
                results.append((site, (record, None, False)))

    # An address that now serves a newer edition supersedes older entries at the same address.
    newest_at: dict[str, int] = {}
    for s in sites.values():
        if s["status"] == "collected":
            newest_at[s["url"]] = max(newest_at.get(s["url"], 0), s["year"])
    old = {r["id"]: r for r in prev_records}
    records = []
    for site, (record, todo, transient) in results:
        if record is None and site["year"] < newest_at.get(site["url"], 0):
            site["status"] = "superseded"
            continue
        if record is None and transient and site["id"] in old:
            last = dt.date.fromisoformat(old[site["id"]]["last_verified"])
            if (today - last).days <= STALE_DAYS:
                record = old[site["id"]] | {"stale": True}
                site["status"] = "stale"
        if record and unsafe_urls(record):
            todos.append(_todo(site, "unsafe-url", f"not published: {unsafe_urls(record)[0]!r} is not a web address"))
            site["status"], record = "unsafe-url", None
        if record:
            records.append(record)
        if todo:
            todos.append(todo)
    records.sort(key=lambda r: (r["deadline"], r["id"]))
    todos.sort(key=lambda t: (t["scope"] != "source", t["id"]))
    for s in sites.values():
        s["name"] = f"{ADAPTERS[s['series']].acronym if s['series'] in ADAPTERS else s['series'].upper()} {s['year']}"
    return {"sites": sorted(sites.values(), key=lambda s: s["id"]), "rollover": rollover,
            "records": records, "todos": todos}
