"""Regression tests for the bugs found in the 2026-12-01 code review (one test per bug, numbered as in the review)."""
import gzip
import http.server
import os
import sys
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import fixture_site  # noqa: E402
from seokit import audit, content, crawl, gsc, indexnow, logs, net, report, robots, schema, schemagen, sitemap  # noqa: E402
from seokit.net import Fetcher  # noqa: E402
from seokit.page import Page  # noqa: E402


def serve(routes):
    handler = type("H", (fixture_site._Handler,), {"routes": {}})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    handler.routes = routes(base) if callable(routes) else routes
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return base, srv


H = {"Content-Type": "text/html; charset=utf-8"}


class TestNet(unittest.TestCase):
    def test_01_relative_and_bad_urls_never_raise(self):
        for u in ("/sitemap.xml", "javascript:alert(1)", "example.com", "https://[bad/x"):
            r = net.raw_fetch(u)
            self.assertIsNone(r["status"])
            self.assertTrue(r["error"])

    def test_05_non_ascii_urls_are_encoded(self):
        base, srv = serve({"/ar/%D9%85%D9%86%D8%AA%D8%AC%D8%A7%D8%AA": (200, H, "<h1>ok</h1>"), "*": (404, H, "no")})
        self.assertEqual(net.raw_fetch(base + "/ar/منتجات")["status"], 200)
        self.assertEqual(net.normalize("/ar/منتجات", base + "/"), base + "/ar/%D9%85%D9%86%D8%AA%D8%AC%D8%A7%D8%AA")
        srv.shutdown()
        srv.server_close()

    def test_13_redirect_to_file_is_refused(self):
        base, srv = serve({"/x": (302, {"Location": "file:///etc/hostname"}, ""), "*": (404, H, "")})
        r = net.raw_fetch(base + "/x")
        self.assertIsNone(r["status"])
        self.assertEqual(r["body"], b"")
        self.assertIn("not an http(s) URL", r["error"])
        srv.shutdown()
        srv.server_close()

    def test_14_truncated_gzip_does_not_raise(self):
        body = gzip.compress(b"<urlset>" + b"<url><loc>https://x.com/a</loc></url>" * 5000 + b"</urlset>")
        self.assertIsInstance(net._decode_body(body[:200], {"content-encoding": "gzip"}), bytes)


class TestPage(unittest.TestCase):
    def test_02_malformed_link_does_not_crash(self):
        p = Page("https://x.com/", '<a href="https://[YOUR-DOMAIN]/x">a</a><a href="/ok">b</a>')
        self.assertEqual([a["href"] for a in p.anchors], ["https://x.com/ok"])

    def test_08_svg_title_ignored(self):
        p = Page("https://x.com/", "<head><title>Real Page Title</title></head><body><svg><title>Search icon</title></svg>")
        self.assertEqual((p.title, p.title_count), ("Real Page Title", 1))

    def test_12_nested_nav_divs(self):
        html = ('<div role="navigation"><div>Menu</div><a href="/p">Products Services Contact</a></div>'
                "<main><p>" + "Real body text about panels. " * 10 + "</p></main>")
        p = Page("https://x.com/", html)
        self.assertNotIn("Products", p.main_text)
        self.assertTrue(p.anchors[0]["chrome"])

    def test_19_base_href(self):
        p = Page("https://x.com/a/b.html", '<base href="https://x.com/shop/"><a href="item-1">i</a>')
        self.assertEqual(p.anchors[0]["href"], "https://x.com/shop/item-1")

    def test_24_noindex_variants(self):
        self.assertTrue(Page("u", '<meta name="robots" content="follow, none">').noindex)
        self.assertTrue(Page("u", "<p>x</p>", {"x-robots-tag": "none"}).noindex)
        self.assertTrue(Page("u", '<meta name="robots" content="index"><meta name="robots" content="noindex">').noindex)
        self.assertFalse(Page("u", "<p>x</p>", {"x-robots-tag": "otherbot: noindex"}).noindex)
        self.assertTrue(Page("u", "<p>x</p>", {"x-robots-tag": "googlebot: noindex"}).noindex)

    def test_28_jsonld_type_with_charset(self):
        p = Page("u", '<script type="application/ld+json; charset=utf-8">{"@type":"Organization","name":"X"}</script>')
        self.assertEqual(p.ld_types, ["Organization"])

    def test_33_parser_error_recovers(self):
        p = Page("u", "<html><body><![foo[ bar ]]><h1>Head</h1><p>" + "word " * 100 + "</p></body></html>")
        self.assertEqual(p.h1, ["Head"])
        self.assertGreater(p.words, 90)

    def test_canonical_from_link_header(self):
        p = Page("https://x.com/a", "<p>x</p>", {"link": '<https://x.com/a>; rel="canonical"'})
        self.assertEqual(p.canonicals, ["https://x.com/a"])
        self.assertTrue(p.canonical_from_header)

    def test_og_site_name(self):
        self.assertEqual(Page("u", '<meta property="og:site_name" content="Acme">').og["og:site_name"], "Acme")


class TestContent(unittest.TestCase):
    def test_03_bad_dates_ignored(self):
        p = Page("u", '<meta property="article:modified_time" content="0000-00-00T00:00:00"><p>x</p>'
                      '<script type="application/ld+json">{"@type":"Article","dateModified":"2024-02-30"}</script>')
        self.assertIsNone(content.analyze(p)["signals"]["days_since_update"])

    def test_04_signals_use_whole_text(self):
        paras = "".join("<p>We ship 1,240 parts in 3 days, a world-class seamless service across 12 cities.</p>"
                        for _ in range(6))
        p = Page("u", "<h1>T</h1>" + paras + "<p>Contact us for anything you need today please.</p>")
        sig = content.analyze(p)["signals"]
        self.assertGreaterEqual(sig["statistics"], 6)  # one "3 days" per paragraph, not just the last block
        self.assertIn("world-class", sig["filler_phrases"])

    def test_32_authority_by_host_suffix(self):
        self.assertFalse(content.is_authoritative("https://www.interiors.com/x"))
        self.assertFalse(content.is_authoritative("https://www.education.com/"))
        self.assertTrue(content.is_authoritative("https://www.moh.gov.sa/x"))

    def test_question_headings(self):
        self.assertFalse(content.is_question("Who We Are"))
        self.assertFalse(content.is_question("How It Works"))
        self.assertTrue(content.is_question("How long does delivery take"))


class TestRobots(unittest.TestCase):
    def test_06_bom(self):
        self.assertFalse(robots.allows(robots.parse("﻿User-agent: *\nDisallow: /\n"), "googlebot", "/"))

    def test_07_empty_user_agent(self):
        r = robots.parse("User-agent:\nDisallow: /private\n\nUser-agent: *\nDisallow: /\n")
        self.assertFalse(robots.allows(r, "googlebot", "/"))

    def test_22_exact_tokens(self):
        r = robots.parse("User-agent: Applebot\nDisallow: /a\n\nUser-agent: Googlebot/2.1\nDisallow: /g\n\n"
                         "User-agent: Google\nDisallow: /\n")
        self.assertTrue(robots.allows(r, "applebot-extended", "/a"))
        self.assertFalse(robots.allows(r, "googlebot", "/g"))
        self.assertTrue(robots.allows(r, "googleother", "/x"))

    def test_23_percent_encoding(self):
        r = robots.parse("User-agent: *\nDisallow: /caf%c3%a9\n")
        self.assertFalse(robots.allows(r, "x", "https://x.com/café"))
        self.assertFalse(robots.allows(r, "x", "/caf%C3%A9"))


class TestSchema(unittest.TestCase):
    def test_20_service_is_not_local_business(self):
        self.assertIsNone(schema.canonical_type("Service"))
        self.assertIsNone(schema.canonical_type("TaxiService"))
        self.assertEqual(schema.canonical_type("Plumber"), "LocalBusiness")

    def test_21_product_inside_offer(self):
        p = Page("u", '<script type="application/ld+json">{"@type":"Offer","price":"10","priceCurrency":"SAR",'
                      '"itemOffered":{"@type":"Product","name":"X"}}</script>')
        self.assertEqual([i for i in schema.validate(p.ld_items) if i["level"] == "error"], [])

    def test_script_tag_escaped(self):
        self.assertNotIn("</script><", schemagen.script_tag({"name": "a</script><b>"}).split("\n", 1)[1][:-10])


class TestSiteLevel(unittest.TestCase):
    def test_09_crawl_never_requests_disallowed(self):
        seen = []

        def routes(base):
            return {"/": (200, H, fixture_site.page("Home page title", "<h1>H</h1><a href='/private/logout'>out</a>"
                                                    "<a href='/a'>a page</a>")),
                    "/a": (200, H, fixture_site.page("A page title", "<h1>A</h1><a href='/'>home</a>")),
                    "/robots.txt": (200, {"Content-Type": "text/plain"}, "User-agent: *\nDisallow: /private/\n"),
                    "*": (404, H, "x")}
        base, srv = serve(routes)
        orig = srv.RequestHandlerClass._send

        def spy(self, head_only=False):
            seen.append(self.path)
            return orig(self, head_only)
        srv.RequestHandlerClass._send = spy
        res = crawl.Crawl(base + "/", max_pages=10, fetcher=Fetcher(delay=0)).run()
        self.assertNotIn("/private/logout", seen)
        self.assertNotIn("CRAWL-BROKEN-LINKS", {f["id"] for f in res["findings"]})
        srv.shutdown()
        srv.server_close()

    def test_10_11_16_audit_false_positives(self):
        def routes(base):
            body = ('<h1>Panels</h1><div style="display:none">We always recommend an annual inspection of panels.</div>'
                    '<script src="/static/app.js"></script><p>' + "Fire alarm panel text. " * 30 + "</p>")
            return {"/": (200, H, fixture_site.page("Fire alarm panels home", body,
                                                    '<meta name="robots" content="index, follow">')),
                    "/p": (200, {**H, "X-Robots-Tag": "noarchive"}, fixture_site.page(
                        "Page two title text", "<h1>P</h1><p>x</p>", '<meta name="robots" content="index, follow">')),
                    "/robots.txt": (200, {"Content-Type": "text/plain"},
                                    f"User-agent: *\nDisallow: /*.json$\nDisallow: /static/\nAllow: /static/*.js$\n"
                                    f"Sitemap: {base}/sitemap.xml\n"),
                    "/sitemap.xml": (200, {"Content-Type": "application/xml"},
                                     f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{base}/</loc>'
                                     f'</url><url><loc>{base}/p</loc></url></urlset>'),
                    "*": (404, H, "x")}
        base, srv = serve(routes)
        res = audit.SiteAudit(base + "/", max_pages=5, fetcher=Fetcher(delay=0), live_bot_test=False).run()
        got = {f["id"] for f in res["findings"]}
        self.assertNotIn("HIDDEN-INSTRUCTIONS", got)
        self.assertNotIn("ROBOTS-BLOCKS-ASSETS", got)
        self.assertIn("NOARCHIVE", got)
        srv.shutdown()
        srv.server_close()

    def test_15_text_and_rss_sitemaps(self):
        def routes(base):
            return {"/s.txt": (200, {"Content-Type": "text/plain"}, f"{base}/a\n{base}/b\n"),
                    "/feed": (200, {"Content-Type": "application/rss+xml"},
                              f"<rss><channel><item><link>{base}/c</link></item></channel></rss>"),
                    "/rel.xml": (200, {"Content-Type": "application/xml"},
                                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>/d</loc></url></urlset>'),
                    "*": (404, H, "x")}
        base, srv = serve(routes)
        data = sitemap.read(Fetcher(delay=0), [base + "/s.txt", base + "/feed", base + "/rel.xml"])
        self.assertEqual(sorted(u["loc"].rsplit("/", 1)[1] for u in data["urls"]), ["a", "b", "c", "d"])
        self.assertEqual([p["id"] for p in data["problems"]], ["SITEMAP-RELATIVE"])
        srv.shutdown()
        srv.server_close()

    def test_17_pagination_followed_18_image_links_named(self):
        def routes(base):
            return {"/": (200, H, fixture_site.page("Home page title", "<h1>H</h1><a href='/blog?page=2'>Older</a>"
                                                    "<a href='/a'><img src='/l.png' alt='Acme home'></a>")),
                    "/blog": (200, H, fixture_site.page("Blog page title", "<h1>B</h1><a href='/'>home</a>")),
                    "/a": (200, H, fixture_site.page("A page title", "<h1>A</h1><a href='/'>home</a>")),
                    "/post": (200, H, fixture_site.page("Post page title", "<h1>P</h1><a href='/'>home</a>")),
                    "/sitemap.xml": (200, {"Content-Type": "application/xml"},
                                     f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{base}/post'
                                     f'</loc></url></urlset>'),
                    "*": (404, H, "x")}
        base, srv = serve(routes)
        srv.RequestHandlerClass.routes["/blog?page=2"] = srv.RequestHandlerClass.routes["/blog"]
        res = crawl.Crawl(base + "/", max_pages=10, fetcher=Fetcher(delay=0)).run()
        crawled = [p["url"] for p in res["pages"]]
        self.assertIn(base + "/blog?page=2", crawled)
        self.assertNotIn("CRAWL-EMPTY-ANCHORS", {f["id"] for f in res["findings"]})
        srv.shutdown()
        srv.server_close()

    def test_26_pages_mode_skips_site_checks(self):
        good, gsrv = fixture_site.serve("good")
        res = audit.SiteAudit(good + "/", pages=[good + "/guide"], fetcher=Fetcher(delay=0), live_bot_test=False).run()
        got = {f["id"] for f in res["findings"]}
        self.assertFalse({"SCHEMA-WEBSITE-MISSING", "SCHEMA-ORG-MISSING", "TRUST-PAGES"} & got)
        gsrv.shutdown()
        gsrv.server_close()


class _StubFetcher:
    """Simulates redirects: `rules(url)` returns (final_url, [hop statuses]) or None for unreachable."""
    count = 0

    def __init__(self, rules):
        self.rules = rules

    def get(self, url, **kw):
        res = self.rules(url)
        if res is None:
            return {"url": url, "final_url": url, "status": None, "error": "dns", "chain": [], "headers": {}, "body": b""}
        final, hops = res
        return {"url": url, "final_url": final, "status": 200, "error": None, "headers": {}, "body": b"",
                "chain": [(h, url) for h in hops]}


class TestHostRedirects(unittest.TestCase):
    def _audit(self, rules):
        a = audit.SiteAudit("https://x.com/", fetcher=_StubFetcher(rules))
        a.host, a.origin, a.sitemap_urls = "x.com", "https://x.com", ["https://x.com/", "https://x.com/guide"]
        a.check_host_redirects()
        return a

    def test_good_one_hop_keeps_path_and_query(self):
        def rules(url):
            if url.startswith("https://www."):
                return None
            return "https://x.com" + url.split("x.com", 1)[1], [301]
        a = self._audit(rules)
        self.assertFalse(a.F.has("HOST-REDIRECTS"))
        self.assertTrue(a.facts["redirect_path_and_query_sample"].startswith("/guide?"))

    def test_path_dropped_or_two_hops_flagged(self):
        def rules(url):
            if url.startswith("http://www."):
                return "https://x.com/", [301, 301]  # two hops and the path is lost
            if url.startswith("https://www."):
                return None
            return "https://x.com" + url.split("x.com", 1)[1], [301]
        a = self._audit(rules)
        ev = next(f for f in a.F.items if f["id"] == "HOST-REDIRECTS")["evidence"]
        self.assertTrue(any("http://www.x.com/guide?" in e for e in ev))


class TestReportAndOthers(unittest.TestCase):
    def test_25_merge_same_problem_once(self):
        f = lambda i, ev, sev="high": {"id": i, "severity": sev, "area": "links", "title": i, "detail": "",  # noqa: E731
                                       "evidence": ev, "pillars": ["seo"]}
        items = report.merge({"audit": {"findings": [f("BROKEN-LINKS", ["a"])]},
                              "crawl": {"findings": [f("CRAWL-BROKEN-LINKS", ["a", "b"])]},
                              "speed": {"findings": [f("CWV-LCP-POOR", ["/x"]), f("CWV-LCP-POOR", ["/y"])]}})
        ids = [i["id"] for i in items]
        self.assertEqual(sorted(ids), ["BROKEN-LINKS", "CWV-LCP-POOR"])
        self.assertEqual(next(i for i in items if i["id"] == "BROKEN-LINKS")["evidence"], ["a", "b"])
        self.assertEqual(next(i for i in items if i["id"] == "CWV-LCP-POOR")["evidence"], ["/x", "/y"])

    def test_29_dev_tld_not_staging(self):
        self.assertFalse(indexnow.looks_like_staging("web.dev"))
        self.assertTrue(indexnow.looks_like_staging("staging.example.com"))

    def test_30_gsc_dates_csv(self):
        res = gsc.analyze(gsc.load("Date,Clicks,Impressions,CTR,Position\n2026-11-01,5,100,5%,7.2\n"))
        self.assertIn("error", res)

    def test_gsc_decimal_comma(self):
        rows = gsc.load("Top queries,Clicks,Impressions,CTR,Position\nx,1,\"1,240\",\"0,25%\",\"8,4\"\n")
        self.assertEqual((rows[0]["impressions"], rows[0]["position"]), (1240.0, 8.4))

    def test_31_referrer_host_match(self):
        lines = ['1.1.1.1 - - [01/Dec/2026:10:00:00 +0000] "GET / HTTP/1.1" 200 1 '
                 '"https://www.google.com/search?q=chatgpt.com+alternatives" "Mozilla"',
                 '1.1.1.2 - - [01/Dec/2026:10:00:00 +0000] "GET / HTTP/1.1" 200 1 "https://bayou.com/" "Mozilla"',
                 '1.1.1.3 - - [01/Dec/2026:10:00:00 +0000] "GET / HTTP/1.1" 200 1 "https://chatgpt.com/" "Mozilla"']
        self.assertEqual(logs.analyze(lines)["ai_referrals"], {"ChatGPT": 1})


if __name__ == "__main__":
    unittest.main()
