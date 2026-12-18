"""Discovery adapter for https://www.opencurious.com/ai-conference-deadlines

What is read, and nothing else:

* list page  -> JSON-LD ``ItemList`` (@id ending ``#deadlines``): the URLs of the
  per-conference detail pages; the last path segment is the slug.
* detail page -> the official website, from (a) the JSON-LD ``Event`` node's ``url``
  or, when the page has no Event node, (b) the single outbound link whose text starts
  with "Official ".

The same JSON-LD also carries dates, locations and descriptions.  They are never read.
"""
from __future__ import annotations

import json
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from ..http import FetchError
from .base import Discovered, DiscoveryResult, is_official_candidate, split_slug


def _jsonld_nodes(soup: BeautifulSoup):
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            doc = json.loads(tag.string or "")
        except ValueError:
            continue
        for item in doc if isinstance(doc, list) else [doc]:
            if isinstance(item, dict):
                yield from (n for n in item.get("@graph", [item]) if isinstance(n, dict))


def list_detail_pages(html: str, list_url: str) -> list[str]:
    host = urlsplit(list_url).netloc
    for node in _jsonld_nodes(BeautifulSoup(html, "html.parser")):
        if node.get("@type") == "ItemList" and str(node.get("@id", "")).endswith("#deadlines"):
            urls = [el.get("url", "") for el in node.get("itemListElement", []) if isinstance(el, dict)]
            urls = [u for u in urls if urlsplit(u).netloc == host]
            declared = node.get("numberOfItems")
            if not urls or (declared is not None and declared != len(urls)):
                raise ValueError("conference ItemList is empty or its numberOfItems does not match")
            return urls
    raise ValueError("JSON-LD ItemList '#deadlines' not found; the page layout has changed")


def official_url(html: str, detail_url: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    events = [n for n in _jsonld_nodes(soup) if n.get("@type") == "Event"]
    if len(events) == 1 and isinstance(events[0].get("url"), str) \
            and is_official_candidate(events[0]["url"], detail_url):
        return events[0]["url"]
    links = {a["href"] for a in soup.find_all("a", href=True)
             if a.get_text(" ", strip=True).lower().startswith("official ")
             and is_official_candidate(a["href"], detail_url)}
    return links.pop() if len(links) == 1 else None


def discover(config: dict, client) -> DiscoveryResult:
    result = DiscoveryResult()
    list_url = config["url"]
    details = list_detail_pages(client.get(list_url).html, list_url)   # raises -> whole source fails
    for detail in details:
        slug = urlsplit(detail).path.rstrip("/").rsplit("/", 1)[-1]
        if not split_slug(slug):
            result.problems.append(f"{detail}: slug {slug!r} is not of the form <series>-<year>")
            continue
        try:
            url = official_url(client.get(detail).html, detail)
        except FetchError as exc:
            result.problems.append(f"{detail}: could not be fetched ({exc})")
            continue
        if url is None:
            result.problems.append(
                f"{detail}: no unambiguous official-site link (needs a JSON-LD Event url or exactly one "
                f"'Official …' outbound link); add the site under official_sites in config/sources.json")
            continue
        result.sites.append(Discovered(slug, url, detail))
    return result
