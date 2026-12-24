import datetime as dt
import io
import json
import unittest
import urllib.error

from helpers import FIXTURES, ROOT, FakeClient, as_html, fixture, fixture_docs

from confdl import render
from confdl.dates import parse_date, parse_range
from confdl.discovery import opencurious, split_slug
from confdl.http import CrawlRefused, PoliteClient, Unreachable
from confdl.official import ADAPTERS
from confdl.official.base import Doc, Evidence
from confdl.pipeline import collect_site, run, verify
from confdl.rollover import bump_year, probe

D = dt.date
from confdl.pipeline import rounds as pipeline_rounds  # noqa: E402
EXPECTED = json.loads((ROOT / "tests/expected.json").read_text(encoding="utf-8"))
TODAY = D(2026, 12, 18)


class Dates(unittest.TestCase):
    def test_single_dates(self):
        for text, want in [
            ("January 4, 2027", D(2027, 1, 4)),
            ("Jan 14 '27 (Anywhere on Earth)", D(2027, 1, 14)),
            ("Mar 05 '26 10:00 PM UTC", D(2026, 3, 5)),
            ("Friday, 30 April 2027", D(2027, 4, 30)),
            ("February 26th, 2027 (23:59 Anywhere on Earth, AoE)", D(2027, 2, 26)),
            ("09 Feb 2027", D(2027, 2, 9)),
            ("Paper Deadline: January 25, 2027", D(2027, 1, 25)),
        ]:
            self.assertEqual(parse_date(text), want, text)

    def test_refuses_ambiguous_or_incomplete(self):
        self.assertIsNone(parse_date("January 29, Anywhere on Earth"))           # no year
        self.assertEqual(parse_date("January 29, Anywhere on Earth", 2027), D(2027, 1, 29))
        self.assertIsNone(parse_date("April 23rd - May 7th, 2027"))              # a range, not a date
        self.assertIsNone(parse_date("16 – 20 August, 2027"))
        self.assertIsNone(parse_date("August 7 to 13, 2027"))
        self.assertIsNone(parse_date("May 3, 2027 - May 6, 2027"))
        self.assertIsNone(parse_date("TBD"))
        self.assertIsNone(parse_date("Thursday (5/28) EOD"))                     # month/day needs a year
        self.assertEqual(parse_date("Thursday (5/28) EOD", 2026), D(2026, 5, 28))
        self.assertIsNone(parse_date("February 30, 2027"))

    def test_ranges(self):
        for text, want in [
            ("August 17–22, 2027", (D(2027, 8, 17), D(2027, 8, 22))),
            ("July 31 – August 6, 2027", (D(2027, 7, 31), D(2027, 8, 6))),
            ("16-21 May 2027", (D(2027, 5, 16), D(2027, 5, 21))),
            ("29 August – 2 September 2027", (D(2027, 8, 29), D(2027, 9, 2))),
            ("Monday, Jan 4 through Friday, Jan 8, 2027", (D(2027, 1, 4), D(2027, 1, 8))),
            ("May 3, 2027 - May 6, 2027", (D(2027, 5, 3), D(2027, 5, 6))),
            ("September 8 – 12th, 2026", (D(2026, 9, 8), D(2026, 9, 12))),
            ("16 – 20 August, 2027", (D(2027, 8, 16), D(2027, 8, 20))),
        ]:
            self.assertEqual(parse_range(text), want, text)
        self.assertEqual(parse_range("June 28 to July 2", 2027), (D(2027, 6, 28), D(2027, 7, 2)))
        self.assertIsNone(parse_range("June 28 to July 2"))
        self.assertIsNone(parse_range("ICME 2027"))


class OfficialAdapters(unittest.TestCase):
    """Each adapter against the recorded text of its own official site."""

    def test_every_adapter_has_a_fixture(self):
        covered = {p.stem.rsplit("-", 1)[0] for p in FIXTURES.glob("*.json")}
        self.assertEqual(set(ADAPTERS), covered)

    def test_fixtures(self):
        for slug, want in EXPECTED.items():
            with self.subTest(slug):
                series, year = split_slug(slug)
                docs = fixture_docs(slug)
                ext = ADAPTERS[series].run(docs, year)
                self.assertEqual(verify(ext, docs), [])
                got = {
                    "edition": ext.edition,
                    "deadlines": [[d.kind, d.date.isoformat(), d.label]
                                  for d in sorted(ext.deadlines, key=lambda d: (d.date, d.kind))],
                    "location": ext.location and ext.location.value,
                    "conference_dates": ext.dates and ext.dates.value,
                    "conference_start": ext.start and ext.start.isoformat(),
                    "conference_end": ext.end and ext.end.isoformat(),
                }
                self.assertEqual(got, want)

    def test_missing_label_yields_nothing_not_a_guess(self):
        docs = fixture_docs("icml-2027")
        docs["dates"].lines = [ln.replace("Full Paper Submission Deadline", "Paper Due") for ln in docs["dates"].lines]
        ext = ADAPTERS["icml"].run(docs, 2027)
        self.assertEqual([d for d in ext.deadlines if d.kind == "paper"], [])
        self.assertTrue(any("Full Paper Submission Deadline" in n for n in ext.notes))

    def test_adapters_stay_on_their_own_site_and_within_page_budget(self):
        for slug in EXPECTED:
            series, year = split_slug(slug)
            specs = ADAPTERS[series].pages(fixture(slug)["url"], year)
            self.assertLessEqual(len(specs), 4, slug)
            self.assertEqual(len({s.url.split("/")[2] for s in specs}), 1, slug)

    def test_verify_drops_facts_without_real_evidence(self):
        docs = fixture_docs("acl-2027")
        ext = ADAPTERS["acl"].run(docs, 2027)
        ext.deadlines[0].evidence = [Evidence(docs["home"].url, "ARR submission deadline January 5, 2027")]
        ext.location.evidence = [Evidence("https://directory.example/acl", "Kyoto, Japan")]
        problems = verify(ext, docs)
        self.assertEqual(len(problems), 2)
        self.assertEqual(ext.deadlines, [])
        self.assertIsNone(ext.location)


LIST = """<html><head><script type="application/ld+json">{"@graph":[
 {"@type":"ItemList","@id":"https://dir.example/list/#deadlines","numberOfItems":3,"itemListElement":[
  {"@type":"ListItem","name":"ICML 2027 paper submission deadline","url":"https://dir.example/list/icml-2027"},
  {"@type":"ListItem","url":"https://dir.example/list/uai-2027"},
  {"@type":"ListItem","url":"https://dir.example/list/vague-2027"}]}]}</script></head></html>"""
DETAIL_EVENT = """<html><script type="application/ld+json">{"@type":"Event","name":"ICML 2027",
 "url":"https://icml.cc/","startDate":"2031-01-01","location":{"name":"Wrongtown"}}</script>
 <a href="https://icml.cc/Conferences/2027/Dates">Official ICML 2027 call for papers</a></html>"""
DETAIL_LINK = """<html><a href="https://www.auai.org/">Official UAI site</a>
 <a href="https://www.linkedin.com/x">LinkedIn</a><a href="/list">Back</a></html>"""
DETAIL_VAGUE = """<html><a href="https://a.example/">Official site</a><a href="https://b.example/">Official mirror</a></html>"""


class Discovery(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient({
            "https://dir.example/list": LIST, "https://dir.example/list/icml-2027": DETAIL_EVENT,
            "https://dir.example/list/uai-2027": DETAIL_LINK, "https://dir.example/list/vague-2027": DETAIL_VAGUE})

    def test_only_slug_and_official_url_are_taken(self):
        res = opencurious.discover({"id": "oc", "url": "https://dir.example/list"}, self.client)
        self.assertEqual([(s.slug, s.url) for s in res.sites],
                         [("icml-2027", "https://icml.cc/"), ("uai-2027", "https://www.auai.org/")])
        self.assertEqual(set(vars(res.sites[0])), {"slug", "url", "reference_url"})

    def test_ambiguous_entry_is_reported_not_guessed(self):
        res = opencurious.discover({"id": "oc", "url": "https://dir.example/list"}, self.client)
        self.assertEqual(len(res.problems), 1)
        self.assertIn("vague-2027", res.problems[0])

    def test_changed_layout_fails_loudly(self):
        self.client.pages["https://dir.example/list"] = "<html><body>redesigned</body></html>"
        with self.assertRaises(ValueError):
            opencurious.discover({"id": "oc", "url": "https://dir.example/list"}, self.client)

    def test_slugs(self):
        self.assertEqual(split_slug("icml-2027"), ("icml", 2027))
        self.assertIsNone(split_slug("icml"))


class Rollover(unittest.TestCase):
    def test_bump_year(self):
        for url, want in [
            ("https://2027.aclweb.org/", "https://2028.aclweb.org/"),
            ("https://aistats.org/aistats2027/", "https://aistats.org/aistats2028/"),
            ("https://aaai.org/conference/aaai/aaai-27/", "https://aaai.org/conference/aaai/aaai-28/"),
            ("https://ijcnn.org/2027", "https://ijcnn.org/2028"),
            ("https://roboticsconference.org/", "https://roboticsconference.org/"),
            ("https://127.org/a27b", "https://127.org/a27b"),
        ]:
            self.assertEqual(bump_year(url, 2027), want)

    def test_live_only_when_page_identifies_new_edition(self):
        new = as_html(["ICASSP 2028", "28 May - 02 June 2028, Tokyo, Japan"])
        res = probe("icassp", 2027, "https://2027.ieeeicassp.org/", FakeClient({"https://2028.ieeeicassp.org/": new}))
        self.assertEqual((res["status"], res["url"], res["year"]), ("live", "https://2028.ieeeicassp.org/", 2028))
        parked = as_html(["ICASSP 2027", "Welcome"])
        res = probe("icassp", 2027, "https://2027.ieeeicassp.org/", FakeClient({"https://2028.ieeeicassp.org/": parked}))
        self.assertEqual(res["status"], "pending")

    def test_missing_or_disallowed_candidate_stays_pending(self):
        self.assertEqual(probe("acl", 2027, "https://2027.aclweb.org/", FakeClient())["status"], "pending")
        refused = FakeClient(refuse={"https://2028.aclweb.org/": "robots.txt disallows /"})
        res = probe("acl", 2027, "https://2027.aclweb.org/", refused)
        self.assertEqual(res["status"], "pending")
        self.assertEqual(refused.requested, [])

    def test_biennial_conferences_skip_a_year(self):
        client = FakeClient({"https://eccv.ecva.net/Conferences/2028": as_html(
            ["The 20th European Conference on Computer Vision -- ECCV 2028"])})
        res = probe("eccv", 2026, "https://eccv.ecva.net/", client)
        self.assertEqual((res["year"], res["status"]), (2028, "live"))

    def test_platform_sites_use_the_adapters_year_pattern(self):
        client = FakeClient({"https://icml.cc/Conferences/2028": as_html(["ICML 2028"])})
        self.assertEqual(probe("icml", 2027, "https://icml.cc/", client)["status"], "live")


class _Resp(io.BytesIO):
    def __init__(self, body, url):
        super().__init__(body.encode())
        self.status, self._url = 200, url
        import email.message
        self.headers = email.message.Message()

    def geturl(self):
        return self._url


class _Opener:
    def __init__(self, robots):
        self.robots, self.opened = robots, []

    def open(self, req, timeout=None):
        url = req.full_url
        self.opened.append(url)
        if url.endswith("/robots.txt"):
            if isinstance(self.robots, Exception):
                raise self.robots
            return _Resp(self.robots, url)
        return _Resp("<html>ok</html>", url)


class Politeness(unittest.TestCase):
    def client(self, robots):
        self.opener = _Opener(robots)
        self.slept = []
        return PoliteClient(opener=self.opener, sleep=self.slept.append)

    def test_disallowed_path_is_never_requested(self):
        c = self.client("User-agent: *\nDisallow: /private/\n")
        with self.assertRaises(CrawlRefused):
            c.get("https://x.example/private/dates")
        self.assertEqual(self.opener.opened, ["https://x.example/robots.txt"])
        self.assertEqual(c.get("https://x.example/cfp").html, "<html>ok</html>")

    def test_excessive_crawl_delay_refused(self):
        c = self.client("User-agent: *\nCrawl-delay: 43200\n")
        with self.assertRaises(CrawlRefused):
            c.get("https://x.example/")
        self.assertEqual(self.opener.opened, ["https://x.example/robots.txt"])

    def test_crawl_delay_is_waited(self):
        c = self.client("User-agent: *\nCrawl-delay: 7\n")
        c.get("https://x.example/a")
        c.get("https://x.example/b")
        self.assertTrue(self.slept and 6 < self.slept[-1] <= 7)

    def test_restricted_or_broken_robots_means_no_crawl(self):
        for code in (403, 500):
            c = self.client(urllib.error.HTTPError("u", code, "x", None, None))
            with self.assertRaises(CrawlRefused):
                c.get("https://x.example/")
        c = self.client(urllib.error.HTTPError("u", 404, "x", None, None))   # no robots.txt: allowed
        self.assertEqual(c.get("https://x.example/").status, 200)
        c = self.client(urllib.error.URLError("dns"))
        with self.assertRaises(Unreachable):
            c.get("https://x.example/")


class Pipeline(unittest.TestCase):
    CONFIG = {"directories": [], "rollover": {"enabled": True},
              "official_sites": [{"id": "icml-2027", "url": "https://icml.cc/"},
                                 {"id": "iccv-2027", "url": "https://iccv.thecvf.com/"},
                                 {"id": "aaai-2027", "url": "https://aaai.org/conference/aaai/aaai-27/"},
                                 {"id": "neurips-2027", "url": "https://neurips.cc/"},
                                 {"id": "newconf-2027", "url": "https://newconf.example/"}]}

    def client(self):
        c = FakeClient(refuse={"https://aaai.org/": "robots.txt asks for a 43200s crawl delay"})
        c.pages["https://newconf.example/"] = as_html(["NewConf 2027", "Deadline: January 1, 2027"])
        return c.add_fixture("icml-2027").add_fixture("iccv-2027")

    def test_run(self):
        out = run(self.CONFIG, [], [], self.client(), TODAY)
        self.assertEqual([r["id"] for r in out["records"]], ["icml-2027"])
        rec = out["records"][0]
        self.assertEqual((rec["deadline"], rec["abstract_deadline"], rec["location"]),
                         ("2027-01-22", "2027-01-14", "Rio de Janeiro, Brazil"))
        self.assertTrue(all(e["url"].startswith("https://icml.cc/") for d in rec["deadlines"] for e in d["evidence"]))
        kinds = {t["id"]: t["kind"] for t in out["todos"]}
        self.assertEqual(kinds, {"aaai-2027": "robots", "iccv-2027": "no-deadline",
                                 "neurips-2027": "not-published", "newconf-2027": "no-adapter"})
        self.assertEqual({r["status"] for r in out["rollover"]}, {"pending"})

    def test_robots_refusal_makes_no_page_request(self):
        c = self.client()
        run(self.CONFIG, [], [], c, TODAY)
        self.assertFalse([u for u in c.requested if "aaai.org" in u])

    def test_rollover_site_is_added_and_collected(self):
        c = self.client()
        for p in fixture("icml-2027")["pages"].values():
            c.pages[p["url"].replace("2027", "2028")] = as_html(
                [ln.replace("2027", "2028").replace("'27", "'28") for ln in p["lines"]])
        out = run(self.CONFIG, [], [], c, TODAY)
        site = next(s for s in out["sites"] if s["id"] == "icml-2028")
        self.assertEqual((site["origin"], site["guessed_from"], site["url"]),
                         ("rollover", "icml-2027", "https://icml.cc/Conferences/2028"))
        self.assertIn("2028-01-22", [r["deadline"] for r in out["records"]])

    def test_edition_mismatch_is_not_published(self):
        c = FakeClient().add_fixture("rss-2027")
        site = {"id": "rss-2028", "series": "rss", "year": 2028, "url": "https://roboticsconference.org/", "origin": "manual"}
        record, todo, _ = collect_site(site, c, TODAY)
        self.assertIsNone(record)
        self.assertEqual(todo["kind"], "edition")

    def test_transient_failure_keeps_last_record_as_stale(self):
        first = run(self.CONFIG, [], [], self.client(), TODAY)
        c = self.client()
        real_get = c.get

        def flaky(url):
            if "icml.cc" in url:
                from confdl.http import FetchError
                raise FetchError("HTTP 503 for " + url)
            return real_get(url)
        c.get = flaky
        later = run(self.CONFIG, first["sites"], first["records"], c, TODAY + dt.timedelta(days=2))
        self.assertEqual([(r["id"], r["stale"]) for r in later["records"]], [("icml-2027", True)])
        much_later = run(self.CONFIG, first["sites"], first["records"], c, TODAY + dt.timedelta(days=40))
        self.assertEqual(much_later["records"], [])

    def test_each_submission_round_is_its_own_entry(self):
        docs = fixture_docs("kdd-2027")
        ext = ADAPTERS["kdd"].run(docs, 2027)
        got = pipeline_rounds([d.as_dict() for d in ext.deadlines])
        self.assertEqual([(r["track"], r["abstract_deadline"], r["deadline"]) for r in got],
                         [("Research Track, First Cycle", "2026-07-19", "2026-07-26"),
                          ("Research Track, Second Cycle", "2027-01-18", "2027-01-25")])
        one = pipeline_rounds([d.as_dict() for d in ADAPTERS["icml"].run(fixture_docs("icml-2027"), 2027).deadlines])
        self.assertEqual([(r["track"], r["abstract_deadline"], r["deadline"]) for r in one],
                         [("", "2027-01-14", "2027-01-22")])

    def test_numeric_dates_are_read_only_when_unambiguous(self):
        self.assertEqual(parse_date("Deadline: 06/15/26"), dt.date(2026, 6, 15))
        self.assertIsNone(parse_date("Deadline: 05/06/26"))
        self.assertEqual(parse_range("August 30 – September 3, 2027"), (dt.date(2027, 8, 30), dt.date(2027, 9, 3)))

    CCFDDL = """- title: AAAI
  confs:
    - year: 2026
      id: aaai26
      link: https://aaai.org/conference/aaai/aaai-26/
      timeline:
        - abstract_deadline: '2025-07-25 23:59:59'
          deadline: '2025-08-01 23:59:59'
      timezone: UTC-12
      date: January 22-25, 2026
      place: Singapore EXPO
    - year: 2027
      id: aaai27
      link: https://aaai.org/conference/aaai/aaai-27/
      timeline:
        - abstract_deadline: '2026-07-21 23:59:59'
          deadline: '2026-07-28 23:59:59'
          rebuttal_deadline: '2026-10-31 23:59:59'
      timezone: UTC-12
      date: February 16-23, 2027
      place: Montréal, Québec, Canada
"""
    SECONDARY_CONFIG = {"directories": [], "rollover": {"enabled": False},
                        "official_sites": [{"id": "aaai-2027", "url": "https://aaai.org/conference/aaai/aaai-27/"},
                                           {"id": "icml-2027", "url": "https://icml.cc/"}],
                        "secondary": {"aaai": {"source": "ccfddl", "ref": "AI/aaai"},
                                      "icml": {"source": "ccfddl", "ref": "AI/icml"}}}

    def test_secondary_source_is_used_only_while_the_official_site_is_unreadable(self):
        raw = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/AI/aaai.yml"
        c = FakeClient({raw: self.CCFDDL}, refuse={"https://aaai.org": "robots.txt disallows /"}).add_fixture("icml-2027")
        out = run(self.SECONDARY_CONFIG, [], [], c, TODAY)
        by_id = {r["id"]: r for r in out["records"]}
        aaai = by_id["aaai-2027"]
        self.assertEqual((aaai["source"], aaai["secondary"]["id"]), ("secondary", "ccfddl"))
        self.assertEqual((aaai["abstract_deadline"], aaai["deadline"]), ("2026-07-21", "2026-07-28"))
        self.assertEqual((aaai["location"], aaai["conference_end"]), ("Montréal, Québec, Canada", "2027-02-23"))
        self.assertIn("github.com/ccfddl", aaai["dates_url"])
        self.assertTrue(all(d["evidence"][0]["quote"] in self.CCFDDL for d in aaai["deadlines"]))
        # the refusal stays on the TODO list, and the official site was never requested
        self.assertEqual([(t["id"], t["kind"], t["secondary"]) for t in out["todos"]], [("aaai-2027", "robots", "ccfddl")])
        self.assertFalse([u for u in c.requested if "aaai.org" in u])
        # a readable official site is never replaced by the secondary source
        self.assertEqual(by_id["icml-2027"]["source"], "official")
        self.assertFalse([u for u in c.requested if u.endswith("icml.yml")])
        self.assertIn("unverified, via [ccfddl]", render.readme_table(out["records"], dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc)))

    def test_secondary_source_without_that_edition_publishes_nothing(self):
        raw = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/AI/aaai.yml"
        c = FakeClient({raw: self.CCFDDL.split("    - year: 2027")[0]}, refuse={"https://aaai.org": "robots.txt disallows /"})
        cfg = self.SECONDARY_CONFIG | {"official_sites": self.SECONDARY_CONFIG["official_sites"][:1]}
        out = run(cfg, [], [], c, TODAY)
        self.assertEqual(out["records"], [])

    def test_ifac_calendar_page(self):
        from confdl.secondary import ifac
        lines = ["ECC 2027 - The International Federation of Automatic Control", "Key dates", "31", "OCT 2026",
                 "Submission deadline", "(Refer to conference website for more detail.)", "13", "JUL 2027", "Start date",
                 "13-16 July 2027"]
        got = ifac.parse(lines, "ecc", 2027)
        self.assertEqual(got["deadlines"][0]["date"], dt.date(2026, 10, 31))
        self.assertEqual(got["dates"][2], (dt.date(2027, 7, 13), dt.date(2027, 7, 16)))
        self.assertIsNone(ifac.parse(lines, "ecc", 2028))

    def test_only_web_addresses_are_published(self):
        from confdl.pipeline import unsafe_urls
        rec = run(self.CONFIG, [], [], self.client(), TODAY)["records"][0]
        self.assertEqual(unsafe_urls(rec), [])
        self.assertEqual(unsafe_urls(rec | {"dates_url": "javascript:alert(1)"}), ["javascript:alert(1)"])
        self.assertEqual(unsafe_urls(rec | {"website": "data:text/html,x"}), ["data:text/html,x"])

    def test_scraped_text_cannot_become_markdown_markup(self):
        self.assertEqual(render.md("[x](http://evil) | `a`"), "\\[x\\](http://evil) \\| \\`a\\`")
        self.assertEqual(render.md("<script>"), "&lt;script>")

    def test_rendering(self):
        out = run(self.CONFIG, [], [], self.client(), TODAY)
        now = dt.datetime(2026, 12, 18, 6, 0, tzinfo=dt.timezone.utc)
        table = render.readme_table(out["records"], now)
        self.assertIn("[ICML 2027](https://icml.cc/)", table)
        self.assertIn("| 2027-01-14 | [**2027-01-22**](https://icml.cc/Conferences/2027/Dates)", table)
        self.assertNotIn("Evidence", table)
        todo = render.readme_todo(out["todos"], out["rollover"])
        self.assertIn("aaai-2027", todo)
        self.assertIn("robots.txt", todo)
        self.assertTrue(render.to_csv(out["records"]).startswith("id,name,track,abstract_deadline,deadline"))
        text = render.replace_block("a\n<!-- TODO:START -->\nold\n<!-- TODO:END -->\nz", render.TODO, "new")
        self.assertEqual(text, "a\n<!-- TODO:START -->\n\nnew\n\n<!-- TODO:END -->\nz")


if __name__ == "__main__":
    unittest.main()
