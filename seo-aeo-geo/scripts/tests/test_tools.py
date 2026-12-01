"""Tests for every tool. Network-free: they run against local fixture sites (fixture_site.py).

    python3 scripts/seo.py selftest        or        python3 -m unittest discover -s scripts/tests -v
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import fixture_site  # noqa: E402
import seo  # noqa: E402
from seokit import (audit, citations, compare, content, crawl, findings, gsc, indexnow, llms, logs, render,  # noqa: E402
                    report, robots, schema, schemagen, sitemap)
from seokit.net import Fetcher  # noqa: E402
from seokit.page import Page  # noqa: E402


def ids(res):
    return {f["id"] for f in res["findings"]}


class Sites:
    bad = good = None

    @classmethod
    def up(cls):
        if not cls.bad:
            cls.bad, _ = fixture_site.serve("bad")
            cls.good, _ = fixture_site.serve("good")
        return cls.bad, cls.good


class TestRobots(unittest.TestCase):
    TXT = ("User-agent: *\nDisallow: /terms$\nDisallow: /shop/cart\nAllow: /shop/cart/public\nDisallow: /*?sort=\n\n"
           "User-agent: GPTBot\nDisallow: /\n\nUser-agent: Googlebot\nDisallow: /nogoogle\n\nSitemap: https://x.com/s.xml\n")

    def setUp(self):
        self.r = robots.parse(self.TXT)

    def test_longest_match_and_allow(self):
        self.assertFalse(robots.allows(self.r, "bingbot", "/shop/cart/1"))
        self.assertTrue(robots.allows(self.r, "bingbot", "/shop/cart/public/x"))

    def test_dollar_anchor_and_wildcard(self):
        self.assertFalse(robots.allows(self.r, "bingbot", "/terms"))
        self.assertTrue(robots.allows(self.r, "bingbot", "/terms-and-conditions"))
        self.assertFalse(robots.allows(self.r, "bingbot", "https://x.com/list?sort=price"))
        self.assertTrue(robots.allows(self.r, "bingbot", "https://x.com/list?a=1&sort=price"))  # Google matches literally

    def test_specific_group_replaces_star(self):
        self.assertFalse(robots.allows(self.r, "gptbot", "/anything"))
        self.assertTrue(robots.allows(self.r, "googlebot", "/terms"))  # googlebot group has no /terms rule
        self.assertFalse(robots.allows(self.r, "googlebot", "/nogoogle"))

    def test_applebot_follows_googlebot_when_not_named(self):
        self.assertFalse(robots.allows(self.r, "applebot", "/nogoogle"))

    def test_sitemaps_and_empty(self):
        self.assertEqual(self.r["sitemaps"], ["https://x.com/s.xml"])
        self.assertTrue(robots.allows(robots.parse(""), "gptbot", "/"))
        self.assertTrue(robots.allows(robots.parse("User-agent: *\nDisallow:\n"), "gptbot", "/x"))

    def test_build_training_optout(self):
        txt = robots.build({"ai_train": False, "ai_search": True}, ["https://x.com/sitemap.xml"])
        r = robots.parse(txt)
        self.assertIn("User-agent: __usage_ai-training", txt)
        self.assertFalse(robots.allows(r, "gptbot", "/"))
        self.assertFalse(robots.allows(r, "claudebot", "/"))
        self.assertTrue(robots.allows(r, "oai-searchbot", "/"))
        self.assertTrue(robots.allows(r, "googlebot", "/"))
        self.assertEqual(r["sitemaps"], ["https://x.com/sitemap.xml"])


class TestPage(unittest.TestCase):
    def test_parse_basics(self):
        html = ('<html lang="ar" dir="rtl"><head><title> T </title><meta name="description" content="D">'
                '<link rel="canonical" href="/c"><link rel="alternate" hreflang="en" href="https://x.com/en">'
                '<script type="application/ld+json">{"@graph":[{"@type":"Organization","name":"X"},{"@type":"WebSite"}]}</script>'
                '</head><body><h1>Head</h1><p>one two three</p><a href="/a">A</a><a href="mailto:x@y.z">m</a>'
                '<button>Buy now</button><script>var hidden = "words";</script></body></html>')
        p = Page("https://x.com/p", html)
        self.assertEqual(p.title, "T")
        self.assertEqual(p.canonicals, ["https://x.com/c"])
        self.assertEqual(p.hreflang, {"en": "https://x.com/en"})
        self.assertEqual(p.ld_types, ["Organization", "WebSite"])
        self.assertEqual((p.lang, p.dir), ("ar", "rtl"))
        self.assertEqual(p.h1, ["Head"])
        self.assertNotIn("hidden", p.text)
        self.assertEqual([a["href"] for a in p.anchors], ["https://x.com/a"])
        self.assertEqual(p.mailto, 1)
        self.assertTrue(any(c["text"] == "Buy now" for c in p.ctas_raw))

    def test_mixed_content_counts_resources_not_links(self):
        html = ('<img src="http://a.com/x.jpg"><script src="http://a.com/x.js"></script>'
                '<link rel="stylesheet" href="https://a.com/x.css"><a href="http://other.com/">link</a>')
        self.assertEqual(audit._mixed(Page("https://x.com/", html)), 2)
        self.assertEqual(audit._mixed(Page("http://x.com/", html)), 0)

    def test_menu_is_not_content(self):
        html = ("<header><nav><ul>" + "<li>Menu item</li>" * 20 + "</ul></nav></header><main><h1>Panels</h1>"
                "<p>Simplex panels in stock in Riyadh, delivered in 3 days across Saudi Arabia to any site.</p>"
                + "<p>" + "Real body text about fire alarm panels and parts. " * 6 + "</p></main>"
                "<footer><ul><li>Privacy</li><li>Terms</li></ul></footer>")
        p = Page("https://x.com/p", html)
        self.assertEqual(p.main_counts["ul"], 0)
        self.assertEqual(p.counts["ul"], 2)
        self.assertNotIn("Menu item", p.main_text)
        sig = content.analyze(p, host="x.com")["signals"]
        self.assertEqual(sig["lists"], 0)
        self.assertTrue(sig["answer_first"])

    def test_broken_jsonld_reported(self):
        p = Page("https://x.com/", '<script type="application/ld+json">{"@type": "Thing",}</script>')
        self.assertEqual(len(p.ld_errors), 1)


class TestSchema(unittest.TestCase):
    def test_product_needs_offer_and_price_format(self):
        msgs = [i["message"] for i in schema.validate([{"@type": "Product", "name": "X"},
                                                      {"@type": "Offer", "price": "SAR 1,200", "priceCurrency": "riyal"}])]
        self.assertTrue(any("offers" in m for m in msgs))
        self.assertTrue(any("plain number" in m for m in msgs))
        self.assertTrue(any("ISO 4217" in m for m in msgs))

    def test_valid_offer_and_dates(self):
        errs = [i for i in schema.validate([{"@type": "Offer", "price": "1200.50", "priceCurrency": "SAR",
                                             "availability": "https://schema.org/InStock"}]) if i["level"] == "error"]
        self.assertEqual(errs, [])
        bad = schema.validate([{"@type": "BlogPosting", "headline": "h", "datePublished": "01/02/2026"}])
        self.assertTrue(any("ISO 8601" in i["message"] for i in bad))

    def test_rating_and_breadcrumb(self):
        msgs = [i["message"] for i in schema.validate([
            {"@type": "AggregateRating", "ratingValue": "7", "ratingCount": "0"},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 2, "name": "a"}]}])]
        self.assertTrue(any("outside" in m for m in msgs))
        self.assertTrue(any("is 0" in m for m in msgs))
        self.assertTrue(any("positions must run" in m for m in msgs))

    def test_local_business_subtype(self):
        self.assertEqual(schema.canonical_type("Electrician"), "LocalBusiness")
        errs = [i for i in schema.validate([{"@type": "Electrician", "name": "E"}]) if i["level"] == "error"]
        self.assertTrue(any("address" in i["message"] for i in errs))

    def test_generator_output_validates(self):
        facts = {"name": "GoodCo", "url": "https://good.example/", "logo": "https://good.example/l.png",
                 "telephone": "+966110000000", "address": {"street": "1 Rd", "city": "Riyadh", "country": "SA"},
                 "same_as": ["https://www.linkedin.com/company/goodco"]}
        objs = [schemagen.organization(facts), schemagen.website(facts),
                schemagen.faq([("Q?", "A.")]), schemagen.breadcrumb([("Home", "https://good.example/")])]
        p = Page("https://good.example/", "".join(schemagen.script_tag(o) for o in objs))
        self.assertEqual([i for i in schema.validate(p.ld_items) if i["level"] == "error"], [])
        self.assertEqual(objs[0]["@type"], "LocalBusiness")
        self.assertNotIn("geo", objs[0])  # never invented


class TestContent(unittest.TestCase):
    def test_good_beats_bad(self):
        bad, good = Sites.up()
        f = Fetcher(delay=0)
        g = seo._fetch_page(f, good + "/guide")
        b = seo._fetch_page(f, bad + "/")
        sg, sb = content.analyze(g, host="127.0.0.1"), content.analyze(b, host="127.0.0.1")
        self.assertGreaterEqual(sg["score"], 70, sg)
        self.assertLess(sb["score"], 40, sb)
        self.assertIn("world-class", sb["signals"]["filler_phrases"])
        self.assertTrue(sg["signals"]["answer_first"])
        self.assertEqual(sg["signals"]["questions_with_short_answer"], 2)

    def test_components_and_gap(self):
        bad, good = Sites.up()
        f = Fetcher(delay=0)
        g = content.components(seo._fetch_page(f, good + "/guide"))
        b = content.components(seo._fetch_page(f, bad + "/about"))
        self.assertTrue(g["comparison_table"] and g["summary_box"] and g["author"])
        gap = content.gap(b, [g, g])
        self.assertTrue(any(m.startswith("comparison_table") for m in gap["missing"]))
        self.assertTrue(any(m.startswith("faq_questions") for m in gap["missing"]))


class TestAuditBadSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bad, _ = Sites.up()
        cls.res = audit.SiteAudit(bad + "/", max_pages=12, fetcher=Fetcher(delay=0)).run()
        cls.ids = ids(cls.res)

    def test_expected_findings(self):
        expected = {"HTTPS", "SOFT-404", "LLMS-MISSING", "ROBOTS-BLOCKS-AI-SEARCH", "ROBOTS-BLOCKS-AI-TRAINING",
                    "ROBOTS-BLOCKS-ASSETS", "PAGE-STATUS", "SITEMAP-REDIRECTS", "JS-ONLY-CONTENT", "NOINDEX-IN-SITEMAP",
                    "NOSNIPPET", "SITEMAP-URL-BLOCKED", "DUP-TITLE", "DUP-DESCRIPTION", "H1-COUNT", "TITLE-LONG",
                    "DESC-MISSING", "CANONICAL-MISSING", "SCHEMA-ORG-MISSING", "SCHEMA-PARSE", "SCHEMA-REQUIRED",
                    "SCHEMA-PRODUCT-NO-OFFER", "LCP-LAZY", "HIDDEN-INSTRUCTIONS", "BROKEN-LINKS",
                    "FAQ-NONE", "FILLER-PHRASES", "TRUST-PAGES", "SITEMAP-LASTMOD"}
        self.assertEqual(expected - self.ids, set(), f"missing; got {sorted(self.ids)}")

    def test_scores_low(self):
        self.assertLess(self.res["scores"]["overall"], 40)

    def test_crawler_table(self):
        rows = {r["crawler"]: r for r in self.res["facts"]["crawlers"]}
        self.assertFalse(rows["OAI-SearchBot"]["robots_allows_home"])
        self.assertTrue(rows["Claude-SearchBot"]["robots_allows_home"])
        self.assertEqual(rows["Googlebot"]["live_status"], 200)


class TestAuditGoodSite(unittest.TestCase):
    def test_clean_site_has_no_serious_findings(self):
        _, good = Sites.up()
        res = audit.SiteAudit(good + "/", max_pages=10, fetcher=Fetcher(delay=0)).run()
        allowed = {"HTTPS", "NO-HSTS"}  # the fixture runs on plain http
        serious = [f"{f['id']}: {f['evidence'][:2]}" for f in res["findings"]
                   if f["severity"] in ("critical", "high", "medium") and f["id"] not in allowed]
        self.assertEqual(serious, [])
        self.assertEqual(res["facts"]["unknown_url_status"], 404)


class TestCrawl(unittest.TestCase):
    def test_bad_site_graph(self):
        bad, _ = Sites.up()
        res = crawl.Crawl(bad + "/", max_pages=30, fetcher=Fetcher(delay=0)).run()
        got = ids(res)
        for want in ("CRAWL-BROKEN-LINKS", "CRAWL-LINKS-TO-REDIRECTS", "CRAWL-ORPHANS", "CRAWL-DEEP",
                     "CRAWL-GENERIC-ANCHORS", "CRAWL-BLOCKED", "CRAWL-DEAD-ENDS"):
            self.assertIn(want, got)
        orphans = next(f for f in res["findings"] if f["id"] == "CRAWL-ORPHANS")["evidence"]
        self.assertTrue(any(u.endswith("/orphan") for u in orphans))
        self.assertFalse(any(u.endswith("/about") for u in orphans))
        deep = next(f for f in res["findings"] if f["id"] == "CRAWL-DEEP")["evidence"]
        self.assertTrue(any(e.startswith("depth 4") and e.endswith("/deep4") for e in deep))

    def test_good_site_clean(self):
        _, good = Sites.up()
        res = crawl.Crawl(good + "/", max_pages=30, fetcher=Fetcher(delay=0)).run()
        self.assertEqual([f["id"] for f in res["findings"] if f["severity"] in ("critical", "high", "medium")], [])


class TestSitemapSample(unittest.TestCase):
    def test_sample_covers_sections(self):
        urls = [f"https://x.com/shop/p{i}" for i in range(50)] + [f"https://x.com/blog/b{i}" for i in range(5)] + \
               ["https://x.com/ar/shop/p1", "https://x.com/about"]
        s = sitemap.sample(urls, 5, first="https://x.com/")
        self.assertEqual(s[0], "https://x.com/")
        self.assertTrue(any("/blog/" in u for u in s) and any(u.endswith("/about") for u in s))
        self.assertEqual(len(s), 5)


@unittest.skipUnless(render.available(), "Playwright not installed")
class TestRender(unittest.TestCase):
    def test_js_only_page_detected(self):
        _, good = Sites.up()
        # a page whose text is injected by JavaScript
        fixture_site._Handler.routes = {}
        bad, srv = fixture_site.serve("bad")
        srv.RequestHandlerClass.routes["/spa"] = (200, {"Content-Type": "text/html"}, fixture_site.page(
            "Shell", '<div id="root"></div><script>document.getElementById("root").innerHTML = "<h1>Real</h1><p>" + '
                     '"word ".repeat(300) + "</p>"; document.title = "Real title";</script>'))
        res = render.run(bad + "/spa", fetcher=Fetcher(delay=0), throttle=False)
        self.assertTrue(res["measured"], res.get("not_measured"))
        got = ids(res)
        self.assertIn("RENDER-TEXT-JS-ONLY", got)
        self.assertIn("RENDER-TITLE-CHANGED", got)
        self.assertIsNotNone(res["lab"]["lcp"])
        srv.shutdown()


class TestGsc(unittest.TestCase):
    CSV = ("Top queries,Clicks,Impressions,CTR,Position\n"
           "fire alarm panel price,2,900,0.22%,6.1\n"
           "how to reset simplex 4100,10,300,3.33%,8.4\n"
           "goodco,120,400,30%,1.0\n"
           "simplex parts riyadh,40,500,8%,2.2\n"
           "smoke detector,0,5,0%,45\n")

    def test_opportunities(self):
        res = gsc.analyze(gsc.load(self.CSV), brand_terms=["goodco"])
        sd = [r["query"] for r in res["striking_distance"]]
        self.assertIn("fire alarm panel price", sd)
        self.assertNotIn("goodco", sd)
        self.assertIn("fire alarm panel price", [g["query"] for g in res["ctr_gaps"]])
        self.assertIn("how to reset simplex 4100", [q["query"] for q in res["question_queries"]])
        self.assertAlmostEqual(res["brand_share_of_clicks_pct"], round(100 * 120 / 172, 1))

    def test_cannibalisation(self):
        csv = ("query,page,clicks,impressions,ctr,position\npanel price,https://x.com/a,1,300,0.3%,7\n"
               "panel price,https://x.com/b,1,250,0.4%,9\nother,https://x.com/a,5,100,5%,3\n")
        res = gsc.analyze(gsc.load(csv))
        self.assertEqual(res["cannibalisation"][0]["query"], "panel price")


class TestCitations(unittest.TestCase):
    def test_template_and_score(self):
        rows = citations.template(["best fire alarm supplier riyadh"], ["ChatGPT", "Perplexity"], runs=2)
        self.assertEqual(len(rows), 4)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "panel.csv")
            for r, (m, c) in zip(rows, [("y", "y"), ("n", "n"), ("y", "n"), ("y", "y")]):
                r["mentioned (y/n)"], r["cited_our_url (y/n)"] = m, c
                r["cited_urls"] = "https://goodco.example/guide https://other.example/x"
            rows[1]["wrong_facts"] = "says we are in Jeddah"
            citations.write_csv(rows, path)
            res = citations.score(path)
        self.assertEqual(res["overall"]["mention_rate_pct"], 75.0)
        self.assertEqual(res["by_engine"]["ChatGPT"]["citation_rate_pct"], 50.0)
        self.assertEqual(res["wrong_facts"], ["ChatGPT: says we are in Jeddah"])
        lo, hi = citations.wilson(3, 4)
        self.assertTrue(0 < lo < 75 < hi <= 100)


class TestLogs(unittest.TestCase):
    def test_verified_and_spoofed(self):
        import ipaddress
        ranges = {"googlebot": [ipaddress.ip_network("66.249.64.0/19")], "gptbot": [ipaddress.ip_network("20.15.240.64/28")]}
        lines = [
            '66.249.66.1 - - [01/Dec/2026:10:00:00 +0000] "GET /a HTTP/1.1" 200 512 "-" "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"',
            '1.2.3.4 - - [01/Dec/2026:10:00:01 +0000] "GET /b HTTP/1.1" 200 512 "-" "Mozilla/5.0 (compatible; Googlebot/2.1)"',
            '20.15.240.65 - - [01/Dec/2026:10:00:02 +0000] "GET /c HTTP/1.1" 404 0 "-" "Mozilla/5.0; compatible; GPTBot/1.3"',
            '9.9.9.9 - - [01/Dec/2026:10:00:03 +0000] "GET /d HTTP/1.1" 200 1 "-" "Mozilla/5.0 (compatible; ClaudeBot/1.0)"',
            '5.5.5.5 - - [01/Dec/2026:10:00:04 +0000] "GET /e?utm_source=chatgpt.com HTTP/1.1" 200 1 "-" "Mozilla/5.0 Safari"',
            '5.5.5.6 - - [01/Dec/2026:10:00:05 +0000] "GET /f HTTP/1.1" 200 1 "https://www.perplexity.ai/" "Mozilla/5.0"',
            'garbage line']
        res = logs.analyze(lines, ranges)
        self.assertEqual(res["parsed"], 6)
        self.assertEqual(res["crawlers"]["Googlebot"]["verified"], 1)
        self.assertEqual(res["crawlers"]["Googlebot"]["spoofed"], 1)
        self.assertEqual(res["crawlers"]["GPTBot"]["verified"], 1)
        self.assertEqual(res["crawlers"]["ClaudeBot"]["unverifiable"], 1)
        self.assertEqual(res["ai_referrals"], {"ChatGPT (utm_source)": 1, "Perplexity": 1})


class TestIndexNow(unittest.TestCase):
    def test_guards(self):
        self.assertIn("error", indexnow.submit(["https://staging.x.com/a"], "abcdef12345"))
        self.assertIn("error", indexnow.submit(["https://x.com/a", "https://y.com/b"], "abcdef12345"))
        self.assertIn("error", indexnow.submit(["https://x.com/a"], "bad key!"))

    def test_dry_run_caps_and_checks_key(self):
        fake = {"status": 200, "body": b"abcdef12345", "headers": {}, "chain": [], "error": None}
        with mock.patch.object(indexnow, "raw_fetch", return_value=fake):
            res = indexnow.submit([f"https://x.com/{i}" for i in range(300)], "abcdef12345", cap=200)
        self.assertTrue(res["dry_run"])
        self.assertEqual(res["count"], 200)
        self.assertTrue(res["key_check"]["ok"])


class TestLlmsAndReport(unittest.TestCase):
    def test_llms_from_good_site(self):
        _, good = Sites.up()
        text = llms.build(good + "/", facts={"name": "GoodCo", "phone": "+966 11 000 0000"}, fetcher=Fetcher(delay=0))
        self.assertTrue(text.startswith("# GoodCo"))
        self.assertIn("/guide)", text)
        self.assertEqual(llms.check(text), [])

    def test_compare_and_report(self):
        before = {"audited_at": "1", "scores": {"seo": 50, "aeo": 60, "geo": 70, "overall": 60},
                  "findings": [{"id": "A", "title": "a", "severity": "high", "evidence": [1, 2]},
                               {"id": "B", "title": "b", "severity": "low", "evidence": [1]}]}
        after = {"audited_at": "2", "scores": {"seo": 70, "aeo": 60, "geo": 75, "overall": 68},
                 "findings": [{"id": "B", "title": "b", "severity": "low", "evidence": [1, 2, 3]},
                              {"id": "C", "title": "c", "severity": "medium", "evidence": []}]}
        c = compare.compare(before, after)
        self.assertEqual([f["id"] for f in c["fixed"]], ["A"])
        self.assertEqual([f["id"] for f in c["new"]], ["C"])
        self.assertEqual(c["still_open"][0]["affected_now"], 3)
        self.assertEqual(c["scores"]["seo"]["change"], 20)
        self.assertIn("## Fixed (1)", compare.to_markdown(c))

    def test_scores(self):
        F = findings.Findings()
        F.add("X", "critical", "technical", "x")
        F.add("Y", "high", "ai", "y")
        s = findings.scores(F.items)
        self.assertEqual((s["seo"], s["aeo"], s["geo"]), (75, 65, 65))


class TestCli(unittest.TestCase):
    def test_run_end_to_end(self):
        bad, _ = Sites.up()
        with tempfile.TemporaryDirectory() as d:
            facts = os.path.join(d, "facts.json")
            with open(facts, "w") as fh:
                json.dump({"name": "BadCo", "url": bad + "/"}, fh)
            buf = io.StringIO()
            with redirect_stdout(buf), mock.patch.object(seo.speed, "psi", return_value=(None, "offline test")):
                code = seo.main(["run", bad + "/", "--out", d, "--delay", "0", "--max-pages", "8", "--crawl-pages", "20",
                                 "--facts", facts, "--skip", "render", "presence", "--competitors", bad + "/about"])
            self.assertEqual(code, 0)
            for name in ("report.md", "report.html", "report.json", "audit.json", "crawl.json", "llms.txt.draft",
                         "schema-organization.jsonld", "content_gap.json"):
                self.assertTrue(os.path.exists(os.path.join(d, name)), name)
            with open(os.path.join(d, "report.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertTrue(data["plan"] and data["plan"][0]["severity"] == "critical")
            with open(os.path.join(d, "report.md"), encoding="utf-8") as fh:
                md = fh.read()
            self.assertIn("## Action plan", md)
            self.assertIn("HIDDEN-INSTRUCTIONS", md)

    def test_schema_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.json")
            with open(p, "w") as fh:
                json.dump({"@context": "https://schema.org", "@type": "Product", "name": "X"}, fh)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(seo.main(["schema", p]), 1)

    def test_robots_gen_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            seo.main(["robots-gen", "--sitemap", "https://x.com/sitemap.xml", "--no-ai-train"])
        self.assertIn("User-agent: GPTBot", buf.getvalue())
        self.assertIn("Sitemap: https://x.com/sitemap.xml", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
