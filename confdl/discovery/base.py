"""Type A (directory) sources: they may only tell us *where* official sites are."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit


@dataclass
class Discovered:
    slug: str            # conference identifier, "<series>-<year>"
    url: str             # official conference website
    reference_url: str   # directory page the URL was read from


@dataclass
class DiscoveryResult:
    sites: list[Discovered] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)   # entries the adapter refused to guess


SLUG = re.compile(r"([a-z][a-z0-9]*(?:-[a-z][a-z0-9]*)*)-((?:19|20)\d{2})")


def split_slug(slug: str) -> tuple[str, int] | None:
    m = SLUG.fullmatch(slug)
    return (m.group(1), int(m.group(2))) if m else None


def is_official_candidate(url: str, directory_url: str) -> bool:
    """An official URL must be absolute http(s) and must not live on the directory's own host."""
    parts, own = urlsplit(url), urlsplit(directory_url)
    return parts.scheme in ("http", "https") and bool(parts.netloc) and \
        parts.netloc.lower().removeprefix("www.") != own.netloc.lower().removeprefix("www.")
