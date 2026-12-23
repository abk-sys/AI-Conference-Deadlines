"""Building blocks shared by the per-conference adapters.

There is deliberately no generic "find a deadline on any page" logic here.  An
adapter is written for exactly one official conference website: it names the pages
it reads, the exact labels that site uses, and where the value sits relative to
each label.  What *is* shared is plumbing: turning HTML into text lines, recording
a fact together with the verbatim text it was read from, and strict date parsing.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..dates import parse_date, parse_range

MAX_PAGES = 4  # landing page + at most three CFP / dates pages per conference


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def html_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return [ln for ln in (norm(x) for x in soup.get_text("\n").split("\n")) if ln]


def html_links(html: str, base_url: str) -> list[list[str]]:
    """[link text, absolute URL] for every link on the page (used to find a CFP page whose
    address changes from year to year)."""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.find_all("a", href=True):
        pair = [norm(a.get_text(" ")), urljoin(base_url, a["href"]).split("#")[0]]
        if pair[0] and pair[1].startswith("http") and pair not in out:
            out.append(pair)
    return out


@dataclass
class Doc:
    """One fetched official page, as the ordered list of its visible text lines."""
    url: str
    lines: list[str]
    links: list[list[str]] = field(default_factory=list)

    @classmethod
    def from_html(cls, url: str, html: str) -> "Doc":
        return cls(url, html_lines(html), html_links(html, url))

    def link(self, text_pattern: str) -> str | None:
        """URL of the first link whose text entirely matches ``text_pattern``."""
        rx = re.compile(text_pattern, re.I)
        return next((href for text, href in self.links if rx.fullmatch(text)), None)

    @property
    def text(self) -> str:
        return " ".join(self.lines)

    def find(self, pattern: str, start: int = 0, stop: int | None = None) -> int | None:
        """Index of the first line that *entirely* matches ``pattern`` (case-insensitive)."""
        rx = re.compile(pattern, re.I)
        for i in range(start, min(stop or len(self.lines), len(self.lines))):
            if rx.fullmatch(self.lines[i]):
                return i
        return None

    def find_range(self, start: int = 0, stop: int | None = None, default_year: int | None = None) -> int | None:
        """Index of the first line in the window that is a date range (conference dates)."""
        for i in range(start, min(stop or len(self.lines), len(self.lines))):
            if len(self.lines[i]) < 60 and parse_range(self.lines[i], default_year):
                return i
        return None

    def quote(self, i: int, j: int) -> str:
        """Verbatim text of lines ``i``..``j`` inclusive."""
        return " ".join(self.lines[i:j + 1])


@dataclass
class Evidence:
    url: str
    quote: str

    def as_dict(self):
        return {"url": self.url, "quote": self.quote}


@dataclass
class Deadline:
    kind: str            # "paper" or "abstract"
    label: str           # label exactly as written on the official page
    date: dt.date
    date_text: str       # the exact text the date was parsed from
    evidence: list[Evidence]
    default_year: int | None = None
    track: str = ""      # submission round / track this deadline belongs to ("" = the only one)

    def as_dict(self):
        return {"kind": self.kind, "track": self.track, "label": self.label, "date": self.date.isoformat(),
                "date_text": self.date_text, "evidence": [e.as_dict() for e in self.evidence]}


@dataclass
class TextFact:
    value: str
    evidence: list[Evidence]

    def as_dict(self):
        return {"value": self.value, "evidence": [e.as_dict() for e in self.evidence]}


@dataclass
class Extraction:
    """What one adapter read from one conference's official pages."""
    edition: int | None = None
    edition_evidence: Evidence | None = None
    deadlines: list[Deadline] = field(default_factory=list)
    location: TextFact | None = None
    dates: TextFact | None = None
    start: dt.date | None = None
    end: dt.date | None = None
    dates_url: str | None = None
    notes: list[str] = field(default_factory=list)   # labels the adapter expected but did not find

    # -- helpers used by adapters -----------------------------------------
    def miss(self, what: str, doc: Doc) -> None:
        self.notes.append(f"{what} not found on {doc.url}")

    def deadline(self, kind: str, doc: Doc, label_at: int, date_at: tuple[int, ...] | int,
                 default_year: int | None = None, extra: Evidence | None = None,
                 label: str | None = None, span_from: int | None = None, track: str = "") -> bool:
        """Record a deadline whose label is line ``label_at`` and whose date is written
        on line(s) ``date_at``.  The evidence is the contiguous run of lines covering both."""
        idx = (date_at,) if isinstance(date_at, int) else tuple(date_at)
        if any(i < 0 or i >= len(doc.lines) for i in idx + (label_at,)):
            return False
        date_text = " ".join(doc.lines[i] for i in idx)
        date = parse_date(date_text, default_year)
        if date is None:
            self.notes.append(f"could not read a date from {date_text!r} beside "
                              f"{doc.lines[label_at]!r} on {doc.url}")
            return False
        lo, hi = min(idx + (label_at,)), max(idx + (label_at,))
        if span_from is not None:
            lo = min(lo, span_from)
        ev = [Evidence(doc.url, doc.quote(lo, hi))] + ([extra] if extra else [])
        self.deadlines.append(Deadline(kind, label or doc.lines[label_at], date, date_text, ev, default_year, track))
        self.dates_url = self.dates_url or doc.url
        return True

    def labelled(self, kind: str, doc: Doc, pattern: str, offset: tuple[int, ...] | int = 1,
                 start: int = 0, stop: int | None = None, required: bool = True, **kw) -> bool:
        """Find the line matching ``pattern`` and read the date ``offset`` lines away
        (``1`` = the following line, ``-1`` = the preceding one, ``0`` = the same line)."""
        i = doc.find(pattern, start, stop)
        if i is None:
            if required:
                self.miss(f"{kind} deadline label /{pattern}/", doc)
            return False
        offs = (offset,) if isinstance(offset, int) else offset
        return self.deadline(kind, doc, i, tuple(i + o for o in offs), **kw)

    def set_location(self, value: str, doc: Doc, i: int, j: int | None = None) -> None:
        value = norm(value).strip(" ,.|·")
        if not value or len(value) > 90 or parse_date(value) or parse_range(value) or not re.search(r"[A-Za-z]{2}", value):
            self.notes.append(f"unexpected text where the location should be ({value[:60]!r}) on {doc.url}")
            return
        self.location = TextFact(value, [Evidence(doc.url, doc.quote(i, j if j is not None else i))])

    def set_dates(self, value: str, doc: Doc, i: int, j: int | None = None,
                  default_year: int | None = None) -> None:
        value = norm(value).strip(" ,.|·")
        rng = parse_range(value, default_year)
        if not value or rng is None:
            self.notes.append(f"could not read conference dates from {value!r} on {doc.url}")
            return
        self.dates = TextFact(value, [Evidence(doc.url, doc.quote(i, j if j is not None else i))])
        self.start, self.end = rng


@dataclass
class PageSpec:
    role: str
    url: str
    required: bool = True


class Adapter:
    """Base class: one subclass per official conference website."""
    series: str = ""        # slug prefix used in conference ids, e.g. "icml"
    acronym: str = ""       # short display name, e.g. "ICML"
    edition_pattern: str = ""   # regex with one group capturing the edition year on the landing page
    interval: int = 1           # years between editions (2 for biennial conferences)

    def site_url(self, year: int) -> str | None:
        """URL of this conference's site for ``year`` when the site has a known per-year
        address.  ``None`` means "derive it from last year's URL" (see rollover.py)."""
        return None

    def pages(self, url: str, year: int) -> list[PageSpec]:
        return [PageSpec("home", url)]

    def more_pages(self, docs: dict[str, Doc], year: int) -> list[PageSpec]:
        """Further pages whose address is only known from a link on an already fetched page."""
        return []

    def extract(self, docs: dict[str, Doc], year: int, out: Extraction) -> None:
        raise NotImplementedError

    # -- shared -----------------------------------------------------------
    def read_edition(self, doc: Doc, out: Extraction) -> None:
        rx = re.compile(self.edition_pattern, re.I)
        for i, line in enumerate(doc.lines):
            m = rx.search(line)
            if m:
                y = m.group(1)
                out.edition = int(y) if len(y) == 4 else 2000 + int(y)
                out.edition_evidence = Evidence(doc.url, doc.quote(i, i))
                return
        out.miss(f"edition marker /{self.edition_pattern}/", doc)

    def run(self, docs: dict[str, Doc], year: int) -> Extraction:
        out = Extraction()
        if "home" in docs:
            self.read_edition(docs["home"], out)
        self.extract(docs, year, out)
        return out
