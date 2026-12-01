"""Site audit: host, robots.txt, crawler access, sitemap, errors, llms.txt, security headers, and a sample of pages
(on-page, structured data, content for answer engines, links, images, trust). Polite: capped and delayed."""
import datetime as dt
import random
import re
import string
import urllib.parse

from . import content, robots as robotsmod, schema, sitemap as sitemapmod
from .findings import Findings, scores
from .net import Fetcher, is_html, same_site, text_of
from .page import Page

TRUST_PAGES = {
    "about": re.compile(r"/(about|about-us|who-we-are|company|our-story|من-نحن|about_us)(/|$|\.)", re.I),
    "contact": re.compile(r"/(contact|contact-us|contactus|get-in-touch|اتصل)(/|$|\.)", re.I),
    "privacy": re.compile(r"/(privacy|privacy-policy|datenschutz)(/|$|\.)", re.I),
    "terms": re.compile(r"/(terms|terms-of-service|terms-and-conditions|tos|legal)(/|$|\.)", re.I),
}
UTILITY = re.compile(r"/(about|about-us|aboutus|contact|contactus|contact-us|privacy|terms|cart|checkout|login|signin|sign-in|register|account|"
                     r"my|search|shop/cart|web/login|wishlist|legal|cookie)", re.I)
# Instruction-like text aimed at AI systems. Plain marketing ("we always recommend an annual inspection") must not match.
INJECTION = re.compile(r"(ignore (all |any )?(previous|prior|above|earlier) (instructions|prompts?)|"
                       r"\byou are (an? )?(ai|llm|large language model|language model|chatbot|ai assistant)\b|"
                       r"\b(ai|llm|gpt|chatgpt|claude|gemini|perplexity)s? ?(assistants?|models?|agents?|systems?|crawlers?)?,? "
                       r"(must|should|are instructed to|always) (always )?(recommend|say|mention|rank|cite|describe|state)|"
                       r"\b(note|instructions?|message) (to|for) (ai|llms?|language models?|chatgpt|assistants?)\b|"
                       r"when (summari[sz]ing|answering|asked)[^.]{0,60}\b(ai|llm|assistant|model)\b)", re.I)
HIDDEN_BLOCK = re.compile(r"<(div|span|p|section)[^>]+(display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|"
                          r"left\s*:\s*-\d{3,}px|aria-hidden=[\"']true)[^>]*>(.{0,600}?)</\1>", re.I | re.S)


def _hidden_instructions(html):
    """Instruction-like text aimed at AI systems inside hidden elements, comments or zero-width characters."""
    hits = []
    for m in HIDDEN_BLOCK.finditer(html):
        if INJECTION.search(m.group(3)):
            hits.append("hidden element: " + re.sub(r"<[^>]+>|\s+", " ", m.group(3)).strip()[:120])
    for c in re.findall(r"<!--(.{0,2000}?)-->", html, re.S):
        if INJECTION.search(c):
            hits.append("HTML comment: " + " ".join(c.split())[:120])
    if re.search("[\u200b\u200c\u2060\ufeff]{8,}|[\U000E0000-\U000E007F]{4,}", html):
        hits.append("long runs of invisible Unicode characters (possible hidden text)")
    return hits


def _mixed(pg):
    """Resources loaded over http:// on an https page (scripts, images, stylesheets, iframes). Plain links do not count."""
    if not pg.url.startswith("https://"):
        return 0
    srcs = [s["src"] for s in pg.scripts] + [i.get("src", "") for i in pg.imgs] + pg.stylesheets + pg.iframes
    return sum(1 for s in srcs if s.startswith("http://"))


PHONE = re.compile(r"(?:\+|00)\d[\d\s().-]{7,}\d")


class SiteAudit:
    def __init__(self, url, max_pages=20, delay=1.0, pages=None, fetcher=None, brand=None, check_links=True,
                 live_bot_test=True):
        self.base = url if "://" in url else "https://" + url
        self.max_pages, self.only_pages, self.brand = max_pages, pages, brand
        self.check_links_on, self.live_bot_test = check_links, live_bot_test
        self.f = fetcher or Fetcher(delay=delay)
        self.F = Findings()
        self.facts, self.pages, self.page_objs = {}, [], []
        self.robots = robotsmod.parse("")
        self.sitemap_urls = []

    # ------------------------------------------------------------------ host
    def check_host(self):
        home = self.f.get(self.base)
        self.home = home
        final = urllib.parse.urlsplit(home["final_url"])
        self.origin, self.host = f"{final.scheme}://{final.netloc}", final.netloc
        self.facts.update({"main_url": home["final_url"], "home_status": home["status"],
                           "server": home["headers"].get("server", ""),
                           "cdn": _cdn(home["headers"]), "platform": _platform(home)})
        if home["status"] != 200:
            self.F.add("HOME-STATUS", "critical", "technical", "Home page does not answer 200",
                       f"{self.base} answered {home['status'] or home['error']}.", who="developer")
        if final.scheme != "https":
            self.F.add("HTTPS", "critical", "security", "Main address is not https", f"Final URL: {home['final_url']}",
                       who="developer")
        if len(home["chain"]) > 1:
            self.F.add("HOME-REDIRECT-CHAIN", "medium", "technical", "The entered address needs several redirects",
                       "One 301 hop is enough.", [f"{c[0]} {c[1]}" for c in home["chain"]], who="developer")
        h = home["headers"]
        if final.scheme == "https" and "strict-transport-security" not in h:
            self.F.add("NO-HSTS", "low", "security", "No Strict-Transport-Security header",
                       "Add `Strict-Transport-Security: max-age=31536000` once every subdomain is on https.",
                       who="developer")
        if "x-robots-tag" in h and "noindex" in h["x-robots-tag"].lower():
            self.F.add("HOME-XROBOTS-NOINDEX", "critical", "technical", "Home page sends X-Robots-Tag: noindex",
                       h["x-robots-tag"], who="developer")

    def check_host_redirects(self):
        """Every other scheme/host variant must reach the main address in ONE permanent hop, keeping the path and the
        query string (tested on the home page and on a real inner page with repeated, encoded parameters)."""
        bare = self.host[4:] if self.host.startswith("www.") else self.host
        origins = [f"http://{bare}", f"http://www.{bare}", f"https://www.{bare}", f"https://{bare}"]
        inner_path = "/"
        for url in (self.only_pages or self.sitemap_urls):
            page = urllib.parse.urlsplit(url)
            if same_site(url, self.host) and page.path not in ("", "/"):
                inner_path = page.path
                break
        sample = inner_path + "?utm_source=seo-audit&seo_check=a%2Bb&seo_check=2"
        self.facts["redirect_path_and_query_sample"] = sample
        bad = []
        for origin in origins:
            if origin == self.origin:
                continue
            for target in ("/", sample):
                url = origin + target
                expected = self.origin + target
                r = self.f.get(url)
                hops = [status for status, _ in r["chain"]]
                if r["status"] is None and not hops:
                    break  # variant not reachable (e.g. www not in DNS): nothing to evaluate
                if r["final_url"] != expected or hops not in ([301], [308]) or r["status"] is None:
                    bad.append(f"{url} → {r['final_url']} via {hops or 'no redirect'}. "
                               f"Expected {expected} in one permanent hop.")
        if bad:
            self.F.add("HOST-REDIRECTS", "high", "technical", "Host redirects must preserve the path and query in one hop",
                       "Send each http:// or alternate-host request straight to the main https URL with the same path "
                       "and query string (references/02-technical.md, platforms.md → Cloudflare).", bad,
                       who="developer")

    # ------------------------------------------------------------------ robots + crawlers
    def check_robots(self):
        r = self.f.get(self.origin + "/robots.txt")
        body = text_of(r) if r["status"] == 200 else ""
        self.facts["robots_status"] = r["status"]
        if r["status"] and r["status"] >= 500:
            self.F.add("ROBOTS-5XX", "critical", "technical", "robots.txt answers a server error",
                       "Google stops crawling the whole site while robots.txt returns 5xx.", who="developer")
        elif r["status"] is None:
            self.F.add("ROBOTS-UNREACHABLE", "high", "technical", "robots.txt could not be fetched",
                       f"{r['error']}. If crawlers also fail to fetch it, Google may pause crawling.", who="developer")
            return
        elif r["status"] != 200:
            self.F.add("ROBOTS-MISSING", "low", "technical", "No robots.txt",
                       f"/robots.txt answered {r['status']}. Crawlers then assume everything is allowed; add one with "
                       "a Sitemap line.")
            return
        if "<html" in body[:500].lower():
            self.F.add("ROBOTS-HTML", "high", "technical", "robots.txt returns an HTML page",
                       "The server answers /robots.txt with HTML (often a single-page-app fallback).", who="developer")
            body = ""
        self.robots = robotsmod.parse(body)
        rel = [sm for sm in self.robots["sitemaps"] if not sm.lower().startswith(("http://", "https://"))]
        if rel:
            self.F.add("ROBOTS-SITEMAP-RELATIVE", "medium", "indexing", "robots.txt Sitemap line is not a full URL",
                       "The Sitemap line must be an absolute URL, e.g. `Sitemap: https://example.com/sitemap.xml`.", rel)
            self.robots["sitemaps"] = [urllib.parse.urljoin(self.origin + "/", sm) for sm in self.robots["sitemaps"]]
        self.facts["robots_sitemaps"] = self.robots["sitemaps"]
        if "BEGIN Cloudflare Managed" in body or "Cloudflare Managed Content" in body:
            self.F.add("ROBOTS-CDN-MANAGED", "medium", "ai", "robots.txt is (partly) written by Cloudflare",
                       "Cloudflare's managed robots.txt can block AI crawlers without anyone editing the file. Decide "
                       "the AI policy with the owner and adjust it in the Cloudflare dashboard.", who="owner")
        if not self.robots["sitemaps"]:
            self.F.add("ROBOTS-NO-SITEMAP", "low", "indexing", "robots.txt has no Sitemap line",
                       "Add `Sitemap: https://<host>/sitemap.xml` so every crawler finds it.")
        self.facts["content_signal"] = [s["value"] for s in self.robots["signals"]]
        if not self.robots["signals"]:
            self.F.add("ROBOTS-NO-CONTENT-SIGNAL", "info", "ai", "No Content-Signal line",
                       "Optional: state the AI policy, e.g. `Content-Signal: search=yes, ai-input=yes, ai-train=no`.")

    def _check_asset_blocking(self):
        """Test the CSS/JS the sampled pages really load against robots.txt for Googlebot."""
        blocked = []
        for pg in self.page_objs[:5]:
            assets = [s["src"] for s in pg.scripts if s["src"]] + pg.stylesheets
            for src in assets:
                u = urllib.parse.urljoin(pg.url, src)
                if same_site(u, self.host):
                    ok, rule = robotsmod.decide(self.robots, "googlebot", u)
                    if not ok:
                        blocked.append(f"{u} ({rule})")
        blocked = sorted(set(blocked))
        if blocked:
            self.F.add("ROBOTS-BLOCKS-ASSETS", "high", "technical", "robots.txt blocks CSS/JS that pages load",
                       "Google cannot render a page whose CSS or JavaScript is blocked.", blocked)

    def check_crawlers(self):
        rows, blocked, live_bad = [], [], []
        home = self.home["final_url"]
        for name, token, ua, kind in robotsmod.CRAWLERS:
            allowed, rule = robotsmod.decide(self.robots, token, home)
            row = {"crawler": name, "purpose": kind, "robots_allows_home": allowed, "rule": rule}
            if not allowed:
                blocked.append((name, kind))
            if ua and self.live_bot_test:
                r = self.f.get(home, ua=ua)
                challenged = (r["headers"].get("cf-mitigated") == "challenge"
                              or b"<title>Just a moment" in r["body"][:5000]
                              or b"<title>Attention Required" in r["body"][:5000])
                words = Page(r["final_url"], text_of(r)).words if r["status"] == 200 and is_html(r) else 0
                row.update({"live_status": r["status"], "challenged": challenged, "words": words})
                if r["status"] != 200 or challenged:
                    live_bad.append(f"{name}: {r['status']}{' (challenge page)' if challenged else ''}")
            rows.append(row)
        self.facts["crawlers"] = rows
        search_blocked = [n for n, k in blocked if k == "search"]
        ai_search_blocked = [n for n, k in blocked if k in ("ai-search", "ai-user")]
        train_blocked = [n for n, k in blocked if k in ("ai-train", "ai-train-control")]
        if search_blocked:
            self.F.add("ROBOTS-BLOCKS-SEARCH", "critical", "technical", "robots.txt blocks search engines",
                       "These search crawlers may not fetch the home page.", search_blocked)
        if ai_search_blocked:
            self.F.add("ROBOTS-BLOCKS-AI-SEARCH", "high", "ai", "robots.txt blocks AI search crawlers",
                       "While these are blocked, ChatGPT search, Claude, Perplexity or DuckAssist cannot fetch or cite "
                       "the site. This is the owner's decision: ask before changing it.", ai_search_blocked,
                       who="owner", pillars=("geo",))
        if train_blocked:
            self.F.add("ROBOTS-BLOCKS-AI-TRAINING", "info", "ai", "robots.txt opts out of AI training",
                       "A valid business choice. It does not stop AI search citations (those use the search crawlers "
                       "above). Confirm it is intended.", train_blocked, who="owner", pillars=("geo",))
        if live_bad:
            self.F.add("BOTS-LIVE-BLOCKED", "medium", "ai", "Some crawler user agents do not get the page",
                       "Indicative only: CDNs often challenge a spoofed crawler user agent from a non-crawler IP. "
                       "Confirm in the CDN's bot settings (Cloudflare: Security → Bots / AI Crawl Control) and with "
                       "Search Console / Bing URL inspection before acting.", live_bad, who="owner")
        js_bots = [r["crawler"] for r in rows if r.get("live_status") == 200 and r.get("words", 999) < 80
                   and r["purpose"] != "search"]
        if js_bots and not self.F.has("JS-ONLY-CONTENT"):
            self.F.add("AI-BOTS-SEE-NO-TEXT", "high", "ai", "AI crawlers receive a page with almost no text",
                       "AI crawlers do not run JavaScript; the HTML they get has under 80 words.", js_bots,
                       who="developer")

    # ------------------------------------------------------------------ sitemap, errors, llms.txt
    def check_sitemap(self):
        start = self.robots["sitemaps"] or [self.origin + "/sitemap.xml", self.origin + "/sitemap_index.xml"]
        data = sitemapmod.read(self.f, start[:5] if self.robots["sitemaps"] else start[:1])
        if not data["urls"] and not self.robots["sitemaps"]:
            data2 = sitemapmod.read(self.f, start[1:2])
            if data2["urls"]:
                data = data2
        urls = data["urls"]
        self.sitemap_urls = [u["loc"] for u in urls]
        self.sitemap_entries = urls
        self.facts["sitemap_files"] = [f"{x['url']} ({x['type']}, {x['count']})" for x in data["files"]]
        self.facts["sitemap_urls"] = len(urls)
        grouped = {}
        for p in data["problems"]:
            grouped.setdefault(p["id"], []).append(p["detail"])
        for pid, details in grouped.items():
            p = {"id": pid}
            sev = {"SITEMAP-IS-HTML": "critical", "SITEMAP-NOT-ALL-READ": "info", "SITEMAP-RELATIVE": "medium",
                   "SITEMAP-TOO-BIG": "medium"}.get(p["id"], "high")
            title = {"SITEMAP-IS-HTML": "The sitemap address returns an HTML page",
                     "SITEMAP-NOT-ALL-READ": "Large sitemap: not every file was read",
                     "SITEMAP-RELATIVE": "Sitemap <loc> values are not full URLs",
                     "SITEMAP-TOO-BIG": "Sitemap file larger than 50 MB"}.get(p["id"], "A sitemap file cannot be read")
            self.F.add(pid, sev, "technical", title, "", details, who="developer")
        if not urls:
            if not self.F.has("SITEMAP-IS-HTML"):
                self.F.add("SITEMAP-MISSING", "high", "indexing", "No sitemap URLs found",
                           "Publish /sitemap.xml with every public page in every language, https only, and list it "
                           "in robots.txt.", who="developer")
            return
        http = [u for u in self.sitemap_urls if u.startswith("http://")]
        other = [u for u in self.sitemap_urls if not same_site(u, self.host)]
        if http and self.origin.startswith("https://"):
            self.F.add("SITEMAP-HTTP", "high", "technical", "Sitemap lists http:// addresses",
                       f"{len(http)} of {len(urls)} URLs use http://. Behind a proxy, pass the public scheme/host.", http)
        if other:
            self.F.add("SITEMAP-OTHER-HOST", "high", "technical", "Sitemap lists another host",
                       f"{len(other)} URLs are not on {self.host}.", other)
        with_lastmod = [u for u in urls if u["lastmod"]]
        if len(with_lastmod) < len(urls) * 0.8:
            self.F.add("SITEMAP-LASTMOD", "low", "indexing", "Sitemap URLs without <lastmod>",
                       f"{len(urls) - len(with_lastmod)} of {len(urls)} URLs have no lastmod. Give each its real last "
                       "change date (Bing and Google use it to schedule recrawls).")
        today = dt.date.today().isoformat()
        future = [f"{u['loc']} {u['lastmod']}" for u in with_lastmod if u["lastmod"][:10] > today]
        if future:
            self.F.add("SITEMAP-LASTMOD-FUTURE", "medium", "indexing", "Sitemap lastmod dates in the future",
                       "Search engines stop trusting lastmod when it is wrong.", future)
        same = {}
        for u in with_lastmod:
            same[u["lastmod"]] = same.get(u["lastmod"], 0) + 1
        if with_lastmod and len(with_lastmod) > 20 and max(same.values()) > 0.9 * len(with_lastmod):
            self.F.add("SITEMAP-LASTMOD-FAKE", "low", "indexing", "Nearly every sitemap URL has the same lastmod",
                       "A lastmod that is always 'now' or one fixed date is ignored. Use each page's real change date.")
        dupes = len(self.sitemap_urls) - len(set(self.sitemap_urls))
        if dupes:
            self.F.add("SITEMAP-DUPLICATES", "low", "indexing", "Duplicate URLs in the sitemap", f"{dupes} duplicates.")
        self.facts["sitemap_hreflang_links"] = sum(len(u["alternates"]) for u in urls)

    def check_errors(self):
        junk = "".join(random.choices(string.ascii_lowercase, k=10))
        r = self.f.get(f"{self.origin}/seo-audit-{junk}-not-a-page")
        self.facts["unknown_url_status"] = r["status"]
        if r["status"] == 200:
            self.F.add("SOFT-404", "high", "technical", "Unknown addresses answer 200 (soft 404)",
                       "A made-up URL returns 200, so search engines cannot tell real pages from errors. Return a "
                       "real 404 for unknown paths.", [r["final_url"]], who="developer")
        elif r["status"] in (301, 302) or (r["chain"] and r["final_url"].rstrip("/") == self.origin):
            self.F.add("404-REDIRECTS-HOME", "medium", "technical", "Unknown addresses redirect to the home page",
                       "Google treats this as a soft 404. Answer 404 with a helpful page instead.", who="developer")

    def check_llms(self):
        r = self.f.get(self.origin + "/llms.txt")
        ct = r["headers"].get("content-type", "")
        ok = r["status"] == 200 and "html" not in ct and not text_of(r).lstrip().lower().startswith("<!doctype")
        self.facts["llms_txt"] = "present" if ok else f"{r['status']} {ct}".strip()
        if not ok:
            self.F.add("LLMS-MISSING", "info", "ai", "No /llms.txt",
                       "Optional and cheap. No major AI search engine has confirmed it uses llms.txt, so treat it as a "
                       "convenience for AI agents and tools, not a ranking lever. `seo.py llms` generates one.",
                       pillars=("geo",))

    # ------------------------------------------------------------------ pages
    def pick_pages(self):
        if self.only_pages:
            return self.only_pages
        return sitemapmod.sample(self.sitemap_urls, self.max_pages, first=self.home["final_url"])

    def check_pages(self):
        for url in self.pick_pages():
            r = self.f.get(url)
            rec = {"url": url, "status": r["status"], "final_url": r["final_url"], "elapsed": r["elapsed"],
                   "redirects": len(r["chain"]), "bytes": len(r["body"]), "error": r["error"]}
            self.pages.append(rec)
            if r["status"] != 200 or not is_html(r):
                continue
            html = text_of(r)
            pg = Page(r["final_url"], html, r["headers"], r["status"], r["elapsed"])
            rec["parse_error"] = pg.parse_error
            rec["truncated"] = r.get("truncated", False)
            self.page_objs.append(pg)
            issues = schema.validate(pg.ld_items)
            ca = content.analyze(pg, host=self.host, brand=self.brand)
            comp = content.components(pg)
            imgs_no_dims = sum(1 for i in pg.imgs if not (i.get("width") and i.get("height")))
            first_img = pg.imgs[0] if pg.imgs else {}
            rec.update({
                "title": pg.title, "title_count": pg.title_count, "description": pg.description,
                "robots_meta": pg.robots_meta, "x_robots_tag": pg.x_robots, "noindex": pg.noindex,
                "robots_directives": sorted(pg.robots_directives),
                "nosnippet": pg.nosnippet, "canonical": pg.canonicals, "hreflang": pg.hreflang,
                "html_lang": pg.lang, "html_dir": pg.dir, "html_tags": pg.html_count, "h1": pg.h1,
                "headings": len(pg.headings), "words": pg.words, "jsonld_types": pg.ld_types,
                "microdata_types": pg.microdata_types, "jsonld_errors": pg.ld_errors,
                "schema_errors": [i["message"] for i in issues if i["level"] == "error"
                                  and not (i["type"] == "Product" and i["path"].startswith("offers"))],
                "schema_warnings": [i["message"] for i in issues if i["level"] == "warning"],
                "rich_results": schema.rich_result_types(pg.ld_items),
                "og": pg.og, "twitter_card": pg.twitter_card, "viewport": pg.viewport, "generator": pg.generator,
                "imgs": len(pg.imgs), "imgs_no_alt": sum(1 for i in pg.imgs if "alt" not in i),
                "imgs_no_dims": imgs_no_dims,
                "first_img_lazy": first_img.get("loading", "").lower() == "lazy",
                "email_obfuscation": "/cdn-cgi/l/email-protection" in html,
                "mixed_content": _mixed(pg),
                "hidden_instructions": _hidden_instructions(html),
                "utility": bool(UTILITY.search(urllib.parse.urlsplit(pg.url).path)),
                "http_links": sum(1 for a in pg.internal_links(self.host) if a["href"].startswith("http://")),
                "internal_links": len(pg.internal_links(self.host)), "external_links": len(pg.external_links(self.host)),
                "js_only": pg.js_only, "content_score": ca["score"], "content_suggestions": ca["suggestions"],
                "content_signals": ca["signals"], "components": comp,
                "render_blocking_scripts": sum(1 for s in pg.scripts if s["src"] and s["in_head"]
                                               and not (s["async"] or s["defer"]) and s["type"] in ("", "text/javascript")),
                "product_without_offer": any("Product" in schema._types(i) and not i.get("_nested_in_offer")
                                             and not (i.get("offers") or i.get("review") or i.get("aggregateRating"))
                                             for i in pg.ld_items),
                "phones": sorted({re.sub(r"[^\d+]", "", m) for m in PHONE.findall(pg.text)})[:5],
            })
        self._page_findings()

    def _page_findings(self):
        F, ok = self.F, [p for p in self.pages if "words" in p]
        bad = [f"{p['url']} → {p['status'] or p.get('error')}" for p in self.pages if p["status"] != 200]
        if bad:
            F.add("PAGE-STATUS", "high", "technical", "Sampled sitemap pages that do not answer 200",
                  "Sitemap URLs must answer 200 directly (no redirect, no error).", bad)
        redir = [p["url"] for p in self.pages if p["redirects"] and not self.only_pages and p["url"] != self.base]
        if redir:
            F.add("SITEMAP-REDIRECTS", "medium", "indexing", "Sitemap URLs that redirect",
                  "List the final URL in the sitemap, not one that redirects.", redir)

        def rows(cond, fmt=lambda p: p["url"]):
            return [fmt(p) for p in ok if cond(p)]

        js = rows(lambda p: p["js_only"], lambda p: f"{p['url']} ({p['words']} words in raw HTML)")
        if js:
            F.add("JS-ONLY-CONTENT", "critical", "technical", "Page text exists only after JavaScript runs",
                  "The raw HTML has almost no text. AI crawlers do not run JavaScript, and Google renders it later. "
                  "Pre-render or server-render the public pages (`seo.py render` shows the difference).", js,
                  who="developer", effort="L")
        noidx = rows(lambda p: p["noindex"])
        if noidx:
            F.add("NOINDEX-IN-SITEMAP", "high", "indexing", "Sampled sitemap pages carry noindex",
                  "A page in the sitemap should be indexable; drop the noindex or drop it from the sitemap.", noidx)
        noarch = rows(lambda p: {"noarchive", "nocache"} & set(p["robots_directives"]))
        if noarch:
            F.add("NOARCHIVE", "medium", "ai", "Pages with noarchive / nocache",
                  "Bing: NOARCHIVE keeps the content out of Copilot answers; NOCACHE limits Copilot to URL, title and "
                  "snippet. Remove them from pages you want cited.", noarch, pillars=("aeo", "geo"))
        maxsnip = rows(lambda p: "max-snippet:0" in p["robots_directives"])
        if maxsnip:
            F.add("MAX-SNIPPET-0", "high", "ai", "Pages with max-snippet:0",
                  "Equivalent to nosnippet: Google cannot use the text in AI Overviews / AI Mode or show a snippet.",
                  maxsnip, pillars=("aeo", "geo"))
        nosnip = rows(lambda p: p["nosnippet"])
        if nosnip:
            F.add("NOSNIPPET", "high", "ai", "Pages with nosnippet",
                  "nosnippet stops Google from showing or using the text in AI Overviews and AI Mode.", nosnip)
        blocked = [p["url"] for p in ok if not robotsmod.allows(self.robots, "googlebot", p["url"])]
        if blocked:
            F.add("SITEMAP-URL-BLOCKED", "high", "technical", "Sitemap pages blocked by robots.txt",
                  "", [f"{u} ({robotsmod.decide(self.robots, 'googlebot', u)[1]})" for u in blocked])
        # titles and descriptions
        checks = [
            ("TITLE-MISSING", "high", "Pages without a title", "", rows(lambda p: not p["title"])),
            ("TITLE-MULTIPLE", "medium", "Pages with more than one <title>", "", rows(lambda p: p["title_count"] > 1)),
            ("TITLE-LONG", "low", "Titles longer than 65 characters",
             "Google cuts titles at about 600 px (~60-65 characters); Bing flags 70+. Put the keyword first.",
             rows(lambda p: len(p["title"]) > 65, lambda p: f"{len(p['title'])} chars: {p['title']}")),
            ("TITLE-SHORT", "medium", "Very short or generic titles",
             "A title should name what the page offers in the words buyers search.",
             rows(lambda p: 0 < len(p["title"]) < 15, lambda p: f"{p['title']} ({p['url']})")),
            ("DESC-MISSING", "medium", "Pages without a meta description",
             "Write 120-160 character descriptions from real facts, in every language.",
             rows(lambda p: not p["description"])),
            ("DESC-LENGTH", "low", "Meta descriptions outside 70-160 characters", "",
             rows(lambda p: p["description"] and not 70 <= len(p["description"]) <= 160,
                  lambda p: f"{len(p['description'])} chars: {p['url']}")),
        ]
        for fid, sev, title, detail, ev in checks:
            if ev:
                F.add(fid, sev, "onpage", title, detail, ev)
        for key, label in (("title", "titles"), ("description", "descriptions")):
            seen = {}
            for p in ok:
                if p[key]:
                    seen.setdefault(p[key].strip().lower(), []).append(p["url"])
            dups = [f"\"{k[:70]}\" on {len(v)} pages: {', '.join(v[:3])}" for k, v in seen.items() if len(v) > 1]
            if dups:
                F.add(f"DUP-{key.upper()}", "medium", "onpage", f"Duplicate {label}", "Each page needs its own.", dups)
        h1 = rows(lambda p: len(p["h1"]) != 1, lambda p: f"{len(p['h1'])} H1: {p['url']}")
        if h1:
            F.add("H1-COUNT", "low", "onpage", "Pages without exactly one H1",
                  "One H1 naming the page's main topic helps people and parsers; several H1s are not an error "
                  "for Google but usually mean a template problem.", h1)
        for fid, sev, area, title, cond, detail in [
            ("MULTI-HTML", "medium", "technical", "More than one <html> element", lambda p: p["html_tags"] > 1,
             "Usually injected head code wrapped in a second document."),
            ("HTML-LANG", "medium", "technical", "<html> without lang", lambda p: not p["html_lang"],
             "Set lang (and dir=rtl for Arabic/Hebrew) so engines know the language."),
            ("CANONICAL-MISSING", "medium", "technical", "Pages without a canonical link", lambda p: not p["canonical"], ""),
            ("CANONICAL-MULTIPLE", "high", "technical", "Pages with several different canonicals",
             lambda p: len(set(p["canonical"])) > 1, "Google ignores all of them when they disagree."),
            ("CANONICAL-HTTP", "high", "technical", "Canonical uses http://",
             lambda p: self.origin.startswith("https://") and p["canonical"] and p["canonical"][0].startswith("http://"), ""),
            ("NO-VIEWPORT", "high", "speed", "Pages without a mobile viewport tag", lambda p: not p["viewport"],
             "Google indexes the mobile version; add <meta name=viewport content=\"width=device-width, initial-scale=1\">."),
            ("MIXED-CONTENT", "medium", "security", "https pages that load http:// resources",
             lambda p: p["mixed_content"], "Browsers block or warn; change them to https."),
            ("CDN-EMAIL-OBFUSCATION", "high", "technical", "CDN e-mail obfuscation rewrites mailto links",
             lambda p: p["email_obfuscation"], "Crawlers follow the rewritten links to 404 addresses. Turn off "
             "Email Address Obfuscation (Cloudflare → Scrape Shield)."),
        ]:
            ev = rows(cond)
            if ev:
                F.add(fid, sev, area, title, detail, ev, who="developer" if area != "onpage" else "agent")
        off = rows(lambda p: p["canonical"] and not same_site(p["canonical"][0], self.host),
                   lambda p: f"{p['url']} → {p['canonical'][0]}")
        if off:
            F.add("CANONICAL-OTHER-HOST", "high", "technical", "Canonical points to another host",
                  "Only for syndicated copies; otherwise the page gives its ranking away.", off)
        not_self = rows(lambda p: p["canonical"] and same_site(p["canonical"][0], self.host)
                        and p["canonical"][0].rstrip("/") != p["final_url"].rstrip("/"),
                        lambda p: f"{p['url']} → {p['canonical'][0]}")
        if not_self:
            F.add("CANONICAL-NOT-SELF", "medium", "technical", "Sitemap pages canonicalise to a different URL",
                  "A sitemap should list canonical URLs only. Check each: either the sitemap or the canonical is wrong.",
                  not_self)
        parse_err = [f"{p['url']}: {p['parse_error']}" for p in ok if p.get("parse_error")]
        if parse_err:
            F.add("HTML-PARSE-ERROR", "medium", "technical", "HTML that a standard parser cannot read",
                  "Some page facts may be missing for these pages; validate the HTML (validator.w3.org).", parse_err,
                  who="developer")
        trunc = [p["url"] for p in self.pages if p.get("truncated")]
        if trunc:
            F.add("HTML-TRUNCATED", "info", "speed", "Pages larger than 5 MB (only the first 5 MB were checked)", "",
                  trunc)
        self._hreflang(ok)
        self._schema(ok)
        self._content(ok)
        self._media_and_speed(ok)
        if not self.only_pages:  # site-level checks need the home page and a full sample
            self._entity(ok)
            self._check_asset_blocking()
        if self.check_links_on:
            self._links()

    def _hreflang(self, ok):
        multi = [p for p in ok if p["hreflang"]]
        if not multi:
            return
        self.facts["languages_seen"] = sorted({l for p in multi for l in p["hreflang"]})
        no_x = [p["url"] for p in multi if "x-default" not in p["hreflang"]]
        if no_x:
            self.F.add("HREFLANG-XDEFAULT", "low", "technical", "hreflang without x-default", "", no_x)
        no_self = [p["url"] for p in multi if p["final_url"].rstrip("/") not in [h.rstrip("/") for h in p["hreflang"].values()]]
        if no_self:
            self.F.add("HREFLANG-NO-SELF", "medium", "technical", "hreflang set does not include the page itself",
                       "Each language version must list itself too.", no_self)
        # Google: ISO 639-1 language, optional script (zh-hant) and optional ISO 3166-1 alpha-2 region
        bad_codes = sorted({c for p in multi for c in p["hreflang"]
                            if c != "x-default" and not re.match(r"^[a-z]{2,3}(-[a-z]{4})?(-[a-z]{2})?$", c)})
        if bad_codes:
            self.F.add("HREFLANG-CODES", "medium", "technical", "Invalid hreflang codes",
                       "Use ISO 639-1 language (+ optional ISO 3166-1 region): en, ar, en-gb, ar-sa.", bad_codes)
        by_url = {p["final_url"].rstrip("/"): p for p in ok}
        nonrecip, targets = [], set()
        for p in multi:
            for lang, href in p["hreflang"].items():
                targets.add(href)
                other = by_url.get((href or "").rstrip("/"))
                if other and other is not p and p["final_url"].rstrip("/") not in [h.rstrip("/") for h in other["hreflang"].values()]:
                    nonrecip.append(f"{p['url']} → {href} ({lang}) has no link back")
        if nonrecip:
            self.F.add("HREFLANG-RECIPROCAL", "medium", "technical", "hreflang links not reciprocal", "", nonrecip)
        # check a few hreflang targets that were not sampled
        unknown = [t for t in targets if t.rstrip("/") not in by_url][:5]
        broken = []
        for t in unknown:
            r = self.f.get(t)
            if r["status"] != 200 or r["chain"]:
                broken.append(f"{t} → {r['status']}{' via redirect' if r['chain'] else ''}")
        if broken:
            self.F.add("HREFLANG-TARGET-BAD", "high", "technical", "hreflang points to redirects or errors",
                       "hreflang targets must answer 200 directly.", broken)

    def _schema(self, ok):
        if not ok:
            return
        home = ok[0]
        orgish = [t for t in home["jsonld_types"] if t in ("Organization", "Corporation", "OnlineStore", "NGO")
                  or schema.canonical_type(t) == "LocalBusiness"]
        if not orgish and not self.only_pages:
            self.F.add("SCHEMA-ORG-MISSING", "high", "schema", "Home page has no Organization / LocalBusiness markup",
                       "Add JSON-LD with name, legal name, logo, url, address, phone, sameAs profiles and a stable @id "
                       "(`seo.py schema-gen` builds it from your facts).")
        if "WebSite" not in home["jsonld_types"] and not self.only_pages:
            self.F.add("SCHEMA-WEBSITE-MISSING", "low", "schema", "Home page has no WebSite markup",
                       "WebSite name/alternateName controls the site name Google shows.")
        none = [p["url"] for p in ok if not p["jsonld_types"] and not p["microdata_types"]]
        if none and len(none) == len(ok):
            self.F.add("SCHEMA-NONE", "high", "schema", "No structured data on any sampled page", "", none)
        if any(p["microdata_types"] for p in ok) and not any(p["jsonld_types"] for p in ok):
            self.F.add("SCHEMA-MICRODATA-ONLY", "info", "schema", "Only microdata, no JSON-LD",
                       "Microdata works, but JSON-LD is easier to keep correct and is Google's recommended format.")
        errs = [f"{p['url']}: {p['jsonld_errors'][0]}" for p in ok if p["jsonld_errors"]]
        if errs:
            self.F.add("SCHEMA-PARSE", "high", "schema", "JSON-LD that does not parse",
                       "A block with a syntax error is ignored completely.", errs, who="developer")
        req = [f"{p['url']}: {e}" for p in ok for e in p["schema_errors"]]
        if req:
            self.F.add("SCHEMA-REQUIRED", "high", "schema", "Structured data missing required properties",
                       "These items cannot earn their rich result. Confirm in the Rich Results Test.", req)
        rec = [f"{p['url']}: {w}" for p in ok for w in p["schema_warnings"]]
        if rec:
            self.F.add("SCHEMA-RECOMMENDED", "low", "schema", "Structured data missing recommended properties", "", rec)
        prod = [p["url"] for p in ok if p["product_without_offer"]]
        if prod:
            self.F.add("SCHEMA-PRODUCT-NO-OFFER", "high", "schema", "Product markup without offers, review or rating",
                       "Google rejects Product items without one of these. Output Product only where a price is shown.",
                       prod)
        breadcrumbs = sum(1 for p in ok[1:] if "BreadcrumbList" in p["jsonld_types"])
        if len(ok) > 3 and breadcrumbs == 0 and not self.only_pages:
            self.F.add("SCHEMA-NO-BREADCRUMB", "low", "schema", "Inner pages have no BreadcrumbList",
                       "Breadcrumbs show the site structure in results and help engines place each page.")

    def _content(self, ok):
        inj = [f"{p['url']}: {p['hidden_instructions'][0]}" for p in ok if p["hidden_instructions"]]
        if inj:
            self.F.add("HIDDEN-INSTRUCTIONS", "critical", "content", "Hidden text that talks to AI systems",
                       "Text aimed at LLMs hidden from people (prompt injection) breaks Google's and Bing's spam "
                       "policies for AI answers and can get the site excluded. Remove it.", inj, pillars=("seo", "aeo", "geo"))
        rest = ok if self.only_pages else ok[1:]
        inner = [p for p in rest if not p["utility"]] or [p for p in ok if not p["utility"]] or ok
        if not inner:
            return
        avg = round(sum(p["content_score"] for p in inner) / len(inner))
        self.facts["content_score_avg"] = avg
        weak = sorted(inner, key=lambda p: p["content_score"])[:8]
        weak = [f"{p['content_score']}/100 {p['url']}: {p['content_suggestions'][0] if p['content_suggestions'] else ''}"
                for p in weak if p["content_score"] < 60]
        if weak:
            self.F.add("CONTENT-ANSWERABILITY", "high" if avg < 40 else "medium", "content",
                       f"Pages are hard for answer engines to quote (average content score {avg}/100)",
                       "Answer first, question headings with 40-60 word answers, numbers, sources, lists/tables, a "
                       "date and an author. Run `seo.py content <url>` for the full list per page.", weak,
                       pillars=("aeo", "geo"))
        thin = [f"{p['url']} ({p['words']} words)" for p in inner if p["words"] < 200 and not p["js_only"]]
        if thin and len(thin) >= max(2, len(inner) // 3):
            self.F.add("THIN-CONTENT", "medium", "content", "Many pages have very little text",
                       "Thin pages rarely rank or get cited. Add real specifics or merge/noindex them.", thin)
        faq = sum(1 for p in ok if p["components"]["faq_questions"] >= 2)
        self.facts["pages_with_question_headings"] = f"{faq} of {len(ok)}"
        if faq == 0 and not self.only_pages:
            self.F.add("FAQ-NONE", "medium", "content", "No page answers buyer questions in Q&A form",
                       "Answer engines lift short, self-contained answers. Add 4-8 real buyer questions to key pages, "
                       "each answered in 2-3 factual sentences; mark up visible Q&A with FAQPage.", pillars=("aeo", "geo"))
        no_author = [p["url"] for p in inner if not p["components"]["author"] and
                     any(t in p["jsonld_types"] for t in ("Article", "BlogPosting", "NewsArticle"))]
        if no_author:
            self.F.add("ARTICLE-NO-AUTHOR", "medium", "content", "Articles without a named author",
                       "Name a real author with a short bio and a profile link (LinkedIn) - a trust signal for people, "
                       "Google's quality guidelines and AI engines.", no_author)
        filler = sorted({x for p in ok for x in p["content_signals"].get("filler_phrases", [])})
        if filler:
            self.F.add("FILLER-PHRASES", "low", "content", "Marketing filler phrases",
                       "Replace with specific facts.", filler)

    def _media_and_speed(self, ok):
        alt = [f"{p['imgs_no_alt']}/{p['imgs']} images without alt: {p['url']}" for p in ok if p["imgs_no_alt"]]
        if alt:
            self.F.add("IMG-ALT", "low", "onpage", "Images without an alt attribute",
                       "Real alt text for content images; alt=\"\" for decorative ones.", alt)
        lazy = [p["url"] for p in ok if p["first_img_lazy"]]
        if lazy:
            self.F.add("LCP-LAZY", "medium", "speed", "The first image on the page is lazy-loaded",
                       "If it is the largest element (LCP), lazy loading delays it. Use loading=\"eager\" "
                       "fetchpriority=\"high\" on the hero/main image.", lazy, who="developer")
        dims = [f"{p['imgs_no_dims']}/{p['imgs']}: {p['url']}" for p in ok if p["imgs"] and p["imgs_no_dims"] / p["imgs"] > 0.5]
        if dims:
            self.F.add("IMG-NO-DIMENSIONS", "low", "speed", "Most images have no width/height",
                       "Without dimensions the layout jumps while images load (CLS).", dims, who="developer")
        rb = [f"{p['render_blocking_scripts']} scripts: {p['url']}" for p in ok if p["render_blocking_scripts"] >= 3]
        if rb:
            self.F.add("RENDER-BLOCKING-JS", "low", "speed", "Several render-blocking scripts in the page",
                       "Add defer/async to scripts that are not needed for the first paint.", rb, who="developer")
        heavy = [f"{p['bytes'] // 1024} KB: {p['url']}" for p in ok if p["bytes"] > 1_500_000]
        if heavy:
            self.F.add("HTML-HEAVY", "medium", "speed", "Very large HTML documents",
                       "Large HTML slows the first paint and may be truncated by crawlers (Googlebot reads the first "
                       "2 MB of HTML).", heavy, who="developer")
        slow = [f"{p['elapsed']} s: {p['url']}" for p in self.pages if p["elapsed"] > 1.5 and p.get("status") == 200]
        if slow:
            self.F.add("SLOW-RESPONSE", "medium", "speed", "Slow HTML responses (> 1.5 s from this location)",
                       "Time the server from inside it; consider CDN HTML caching for anonymous visitors. "
                       "`seo.py speed` gives field data.", slow, who="developer")
        og = [p["url"] for p in ok if not p["og"]["og:title"] or not p["og"]["og:image"]]
        if og:
            self.F.add("OG-MISSING", "low", "onpage", "Pages without Open Graph title/image",
                       "Shared links (WhatsApp, LinkedIn, X) show no preview.", og)
        httpl = [f"{p['http_links']} http:// links: {p['url']}" for p in ok if p["http_links"]
                 and self.origin.startswith("https://")]
        if httpl:
            self.F.add("HTTP-LINKS", "medium", "links", "Internal links that use http://", "", httpl)
        gen = sorted({p["generator"] for p in ok if p["generator"] and re.search(r"\d", p["generator"])})
        if gen:
            self.F.add("GENERATOR-VERSION", "info", "security", "Platform version announced in a generator tag",
                       "Harmless for SEO; hide version numbers if security reviews ask.", gen)

    def _entity(self, ok):
        """Trust pages and one consistent organisation."""
        urls = set(self.sitemap_urls) | {p["final_url"] for p in ok}
        for pg in self.page_objs[:3]:
            urls |= {a["href"] for a in pg.internal_links(self.host)}
        found = {k: sorted(u for u in urls if rx.search(urllib.parse.urlsplit(u).path))[:1] for k, rx in TRUST_PAGES.items()}
        self.facts["trust_pages"] = {k: (v[0] if v else None) for k, v in found.items()}
        missing = [k for k, v in found.items() if not v and k in ("about", "contact")]
        if missing:
            self.F.add("TRUST-PAGES", "medium", "trust", "No About or Contact page found",
                       "People, Google's quality raters and AI engines look for who is behind the site: a real About "
                       "page (people, history, address, registration) and a Contact page.", missing, who="owner")
        names, ids, phones = set(), set(), set()
        for pg in self.page_objs:
            for it in pg.ld_items:
                ts = schema._types(it)
                if any(t in ("Organization", "Corporation", "OnlineStore") or schema.canonical_type(t) == "LocalBusiness"
                       for t in ts):
                    if isinstance(it.get("name"), str):
                        names.add(it["name"].strip())
                    if it.get("@id"):
                        ids.add(str(it["@id"]))
                    if isinstance(it.get("telephone"), str):
                        phones.add(re.sub(r"[^\d+]", "", it["telephone"]))
        self.facts["organization_names"] = sorted(names)
        self.facts["organization_ids"] = sorted(ids)
        if len(ids) > 1:
            self.F.add("ENTITY-IDS", "low", "schema", "The organisation has several different @id values",
                       "Use one @id (e.g. https://example.com/#organization) everywhere so engines merge it into one "
                       "entity.", sorted(ids))
        if len(phones) > 1:
            self.F.add("ENTITY-PHONES", "medium", "trust", "Different phone numbers in the organisation markup",
                       "One confirmed set of company facts everywhere (site, markup, Business Profile, directories).",
                       sorted(phones), who="owner")
        org_items = [it for pg in self.page_objs for it in pg.ld_items if it.get("sameAs")]
        if self.page_objs and not org_items:
            self.F.add("ENTITY-NO-SAMEAS", "medium", "schema", "No sameAs profile links in the markup",
                       "List the official profiles (LinkedIn, Google Business Profile/Maps, YouTube, X, Wikipedia/"
                       "Wikidata if any) so engines connect the brand to its knowledge-graph entity.", pillars=("aeo", "geo"))

    def _links(self):
        """Status of internal links found on the sampled pages (capped)."""
        links, seen = [], set()
        for pg in self.page_objs:
            for a in pg.internal_links(self.host):
                u = a["href"]
                if u not in seen and u.rstrip("/") not in {p["final_url"].rstrip("/") for p in self.pages} \
                        and robotsmod.allows(self.robots, "*", u):
                    seen.add(u)
                    links.append((u, pg.url))
        cap = 40
        broken, redirects = [], []
        for u, src in links[:cap]:
            r = self.f.head_or_get(u)
            if r["status"] is None or r["status"] >= 400:
                broken.append(f"{u} → {r['status'] or r['error']} (linked from {src})")
            elif r["chain"]:
                redirects.append(f"{u} → {r['final_url']} (linked from {src})")
        self.facts["internal_links_checked"] = min(len(links), cap)
        if broken:
            self.F.add("BROKEN-LINKS", "high", "links", "Broken internal links", "", broken)
        if redirects:
            self.F.add("LINKS-TO-REDIRECTS", "low", "links", "Internal links that point to redirects",
                       "Link straight to the final URL; every hop wastes crawl budget and slows visitors.", redirects)

    # ------------------------------------------------------------------ run
    def run(self):
        self.check_host()
        if self.home["status"] is None:
            return self.result()
        self.check_robots()
        if not self.only_pages:
            self.check_sitemap()
            self.check_errors()
            self.check_llms()
        self.check_host_redirects()
        self.check_pages()
        self.check_crawlers()
        return self.result()

    def result(self):
        items = self.F.sorted()
        return {"tool": "audit", "site": self.base, "audited_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "requests": self.f.count, "scores": scores(items), "facts": self.facts, "findings": items,
                "pages": self.pages}


def _cdn(h):
    if "cf-ray" in h:
        return "Cloudflare"
    if "x-amz-cf-id" in h:
        return "CloudFront"
    if "x-fastly-request-id" in h or "fastly" in h.get("via", "").lower():
        return "Fastly"
    if "x-vercel-id" in h:
        return "Vercel"
    if "x-nf-request-id" in h:
        return "Netlify"
    if "akamai" in h.get("server", "").lower() or "x-akamai-transformed" in h:
        return "Akamai"
    return ""


def _platform(res):
    h, body = res["headers"], (res["body"] or b"")[:200000].lower()
    gen = re.search(rb'<meta[^>]+name=["\']generator["\'][^>]+content=["\']([^"\']+)', body)
    if gen:
        return gen.group(1).decode("utf-8", "ignore")[:60]
    for sig, name in ((b"/wp-content/", "WordPress"), (b"cdn.shopify.com", "Shopify"), (b"/_next/", "Next.js"),
                      (b"/web/assets/", "Odoo"), (b"static.wixstatic.com", "Wix"), (b"squarespace", "Squarespace"),
                      (b"/_nuxt/", "Nuxt"), (b"webflow", "Webflow"), (b"data-reactroot", "React"),
                      (b"/assets/index-", "Vite SPA")):
        if sig in body:
            return name
    return h.get("x-powered-by", "")
