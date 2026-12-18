"""Polite HTTP client: robots.txt, crawl delays, per-host pacing, small page budget.

Every request made by the tracker goes through :class:`PoliteClient`.  The client
never bypasses robots.txt: if a host's robots.txt cannot be read, or disallows the
URL, or asks for a crawl delay longer than we are willing to wait, the request is
refused with :class:`CrawlRefused` and the caller records a TODO instead.
"""
from __future__ import annotations

import gzip
import threading
import time
import urllib.error
import urllib.request
import urllib.robotparser
import zlib
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

USER_AGENT = "ai-conference-deadlines-bot/2.0 (polite; respects robots.txt)"
ROBOTS_TOKEN = "ai-conference-deadlines-bot"
DEFAULT_DELAY = 2.0      # seconds between requests to one host when robots.txt is silent
MAX_CRAWL_DELAY = 60.0   # refuse hosts that ask for more than this
MAX_BYTES = 6_000_000
TIMEOUT = 30


class FetchError(Exception):
    """The request was allowed but failed (network error, HTTP error, bad content)."""


class CrawlRefused(FetchError):
    """We chose not to make the request because it would not be a safe/polite crawl."""


class Unreachable(FetchError):
    """The host could not be contacted at all (DNS failure, refused connection, TLS error)."""


@dataclass
class Page:
    url: str          # URL that was requested
    final_url: str    # URL after redirects
    status: int
    html: str


class _NoRedirectOffHost(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but remember every hop so robots can be re-checked."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            hops = getattr(req, "hops", [])
            new.hops = hops + [newurl]
        return new


class PoliteClient:
    def __init__(self, user_agent: str = USER_AGENT, default_delay: float = DEFAULT_DELAY,
                 max_crawl_delay: float = MAX_CRAWL_DELAY, sleep=time.sleep, opener=None):
        self.user_agent = user_agent
        self.default_delay = default_delay
        self.max_crawl_delay = max_crawl_delay
        self._sleep = sleep
        self._opener = opener or urllib.request.build_opener(_NoRedirectOffHost())
        self._robots: dict[str, urllib.robotparser.RobotFileParser | str] = {}
        self._last: dict[str, float] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._cache: dict[str, Page] = {}
        self.request_count = 0

    # -- low level ---------------------------------------------------------
    def _host_lock(self, host: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(host, threading.Lock())

    def _raw(self, url: str) -> Page:
        req = urllib.request.Request(url, headers={
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en",
        })
        self.request_count += 1
        try:
            with self._opener.open(req, timeout=TIMEOUT) as resp:
                body = resp.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise FetchError(f"response larger than {MAX_BYTES} bytes: {url}")
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    body = gzip.decompress(body)
                elif enc == "deflate":
                    try:
                        body = zlib.decompress(body)
                    except zlib.error:
                        body = zlib.decompress(body, -zlib.MAX_WBITS)
                charset = resp.headers.get_content_charset() or "utf-8"
                try:
                    text = body.decode(charset, errors="replace")
                except LookupError:
                    text = body.decode("utf-8", errors="replace")
                return Page(url, resp.geturl(), resp.status, text)
        except urllib.error.HTTPError as exc:
            raise FetchError(f"HTTP {exc.code} for {url}") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise FetchError(f"{type(exc).__name__}: {exc} for {url}") from exc

    def _pace(self, host: str, delay: float) -> None:
        wait = self._last.get(host, 0.0) + delay - time.monotonic()
        if wait > 0:
            self._sleep(wait)

    # -- robots ------------------------------------------------------------
    def _robots_for(self, scheme: str, host: str):
        key = f"{scheme}://{host}"
        if key in self._robots:
            return self._robots[key]
        robots_url = f"{key}/robots.txt"
        parser = urllib.robotparser.RobotFileParser(robots_url)
        req = urllib.request.Request(robots_url, headers={"User-Agent": self.user_agent})
        self.request_count += 1
        result: urllib.robotparser.RobotFileParser | str
        try:
            with self._opener.open(req, timeout=TIMEOUT) as resp:
                text = resp.read(500_000).decode("utf-8", errors="replace")
            if "<html" in text[:2000].lower():
                parser.parse([])          # an HTML page is not a robots file: no rules
            else:
                parser.parse(text.splitlines())
            result = parser
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                result = f"robots.txt is access-restricted (HTTP {exc.code}); treating site as disallowed"
            elif 400 <= exc.code < 500:
                parser.parse([])          # no robots.txt: crawling is allowed
                result = parser
            else:
                result = f"robots.txt unavailable (HTTP {exc.code}); cannot confirm crawling is allowed"
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise Unreachable(f"host unreachable ({type(exc).__name__}: {exc})") from exc
        self._last[host] = time.monotonic()
        self._robots[key] = result
        return result

    def check(self, url: str) -> float:
        """Return the delay to use for ``url`` or raise :class:`CrawlRefused`."""
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise CrawlRefused(f"not an http(s) URL: {url}")
        robots = self._robots_for(parts.scheme, parts.netloc)
        if isinstance(robots, str):
            raise CrawlRefused(robots)
        if not robots.can_fetch(ROBOTS_TOKEN, url):
            raise CrawlRefused(f"robots.txt disallows {parts.path or '/'}")
        delay = robots.crawl_delay(ROBOTS_TOKEN)
        if delay is None:
            rate = robots.request_rate(ROBOTS_TOKEN)
            delay = rate.seconds / rate.requests if rate and rate.requests else None
        if delay is None:
            return self.default_delay
        delay = float(delay)
        if delay > self.max_crawl_delay:
            raise CrawlRefused(
                f"robots.txt asks for a {delay:g}s crawl delay, above the {self.max_crawl_delay:g}s limit")
        return max(delay, self.default_delay)

    # -- public ------------------------------------------------------------
    def get(self, url: str) -> Page:
        url = urlunsplit(urlsplit(url)._replace(fragment=""))
        if url in self._cache:
            return self._cache[url]
        host = urlsplit(url).netloc
        with self._host_lock(host):
            delay = self.check(url)
            self._pace(host, delay)
            try:
                page = self._raw(url)
            finally:
                self._last[host] = time.monotonic()
        # A redirect may land on a different host/path: that target must be allowed too.
        if page.final_url != url:
            final_host = urlsplit(page.final_url).netloc
            with self._host_lock(final_host):
                self.check(page.final_url)
        self._cache[url] = page
        return page
