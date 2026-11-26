#!/usr/bin/env python3
"""SEO / AEO / GEO audit of a website from its URL.

Standard library only (Python 3.9+). Polite by design: a capped sample of pages (default 20) with a delay between
requests. It reads robots.txt, the sitemap, llms.txt and a sample of pages, and tests access for search and AI
crawlers. It writes report.md (for people) and report.json (for agents) into the output folder.

    python3 audit.py https://example.com
    python3 audit.py https://example.com --max-pages 40 --delay 1.5 --out ./audit-example
    python3 audit.py https://example.com --pages https://example.com/ https://example.com/ar   # re-check pages only

The output is a starting point: confirm every finding on the live page before changing anything, and add the manual
checks listed at the end of the report (Search Console, Bing Webmaster Tools, PageSpeed Insights, Rich Results Test).
"""
import argparse
import datetime as dt
import gzip
import json
import os
import random
import re
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

# Cloudflare and other CDNs block default script user agents, so the audit identifies as a normal browser.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36 seo-aeo-geo-audit")
# (name, robots.txt token, user agent for the live test or None when the token is a robots.txt control only, kind)
BOTS = [
    ("Googlebot", "googlebot", "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "search"),
    ("Bingbot", "bingbot", "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)", "search"),
    ("Google-Extended", "google-extended", None, "ai-control"),
    ("Applebot-Extended", "applebot-extended", None, "ai-control"),
    ("GPTBot", "gptbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; +https://openai.com/gptbot", "ai-train"),
    ("OAI-SearchBot", "oai-searchbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot", "ai-search"),
    ("ChatGPT-User", "chatgpt-user", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot", "ai-user"),
    ("ClaudeBot", "claudebot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)", "ai-train"),
    ("Claude-SearchBot", "claude-searchbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-SearchBot/1.0; +https://www.anthropic.com)", "ai-search"),
    ("Claude-User", "claude-user", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +https://www.anthropic.com)", "ai-user"),
    ("PerplexityBot", "perplexitybot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)", "ai-search"),
    ("CCBot", "ccbot", "CCBot/2.0 (https://commoncrawl.org/faq/)", "ai-train"),
]
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
REF = {  # where the fix is explained (references/ folder of the skill)
    "technical": "references/02-technical.md", "onpage": "references/03-on-page.md",
    "schema": "references/04-structured-data.md", "ai": "references/05-ai-answer-engines.md",
    "indexing": "references/07-indexing.md", "speed": "references/08-speed.md",
}


# ---------------------------------------------------------------- HTTP
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def fetch(url, ua=BROWSER_UA, follow=True, timeout=20, max_bytes=4_000_000):
    """GET with a manual redirect loop, so the chain is recorded. Never raises."""
    chain, current, start = [], url, time.time()
    for _ in range(10):
        req = urllib.request.Request(current, headers={"User-Agent": ua, "Accept": "*/*", "Accept-Language": "en"})
        try:
            resp = _OPENER.open(req, timeout=timeout)
            status, headers, body = resp.status, resp.headers, resp.read(max_bytes)
        except urllib.error.HTTPError as err:
            status, headers = err.code, err.headers
            try:
                body = err.read(max_bytes)
            except Exception:  # noqa: BLE001
                body = b""
        except Exception as err:  # noqa: BLE001 - network errors are findings, not crashes
            return {"url": url, "final_url": current, "status": None, "error": f"{type(err).__name__}: {err}",
                    "headers": {}, "body": b"", "chain": chain, "elapsed": round(time.time() - start, 2)}
        hdrs = {k.lower(): v for k, v in (headers.items() if headers else [])}
        if status in (301, 302, 303, 307, 308) and follow and hdrs.get("location"):
            chain.append((status, current))
            current = urllib.parse.urljoin(current, hdrs["location"])
            continue
        if body[:2] == b"\x1f\x8b":
            try:
                body = gzip.decompress(body)
            except OSError:
                pass
        return {"url": url, "final_url": current, "status": status, "error": None, "headers": hdrs, "body": body,
                "chain": chain, "elapsed": round(time.time() - start, 2)}
    return {"url": url, "final_url": current, "status": None, "error": "too many redirects", "headers": {},
            "body": b"", "chain": chain, "elapsed": round(time.time() - start, 2)}


def text_of(res):
    ctype = res["headers"].get("content-type", "")
    m = re.search(r"charset=([\w-]+)", ctype, re.I)
    try:
        return res["body"].decode(m.group(1) if m else "utf-8", errors="replace")
    except LookupError:
        return res["body"].decode("utf-8", errors="replace")


# ---------------------------------------------------------------- robots.txt
def parse_robots(text):
    groups, sitemaps, signals = [], [], []
    agents, rules, in_agents = [], [], False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = (s.strip() for s in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not in_agents and (agents or rules):
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(val.lower())
            in_agents = True
        elif key in ("allow", "disallow"):
            rules.append((key == "allow", val))
            in_agents = False
        elif key == "sitemap":
            sitemaps.append(val)
        elif key == "content-signal":
            signals.append({"agents": list(agents), "value": val})
            in_agents = False
    if agents:
        groups.append((agents, rules))
    return {"groups": groups, "sitemaps": sitemaps, "signals": signals}


def _rule_matches(pattern, path):
    if not pattern:
        return False
    rx = "^" + re.escape(pattern).replace(r"\*", ".*")
    if rx.endswith(r"\$"):
        rx = rx[:-2] + "$"
    return re.match(rx, path) is not None


def robots_allows(robots, token, path):
    """Google's rules: the most specific matching user-agent group(s), then the longest matching rule (allow wins a tie)."""
    best_len, chosen = -1, []
    for agents, rules in robots["groups"]:
        for a in agents:
            if a != "*" and a in token:
                if len(a) > best_len:
                    best_len, chosen = len(a), list(rules)
                elif len(a) == best_len:
                    chosen += rules
    if best_len < 0:
        for agents, rules in robots["groups"]:
            if "*" in agents:
                chosen += rules
    verdict, length = True, -1
    for allow, pattern in chosen:
        if _rule_matches(pattern, path):
            if len(pattern) > length or (len(pattern) == length and allow):
                verdict, length = allow, len(pattern)
    return verdict


# ---------------------------------------------------------------- HTML
class PageParser(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_count = 0
        self.lang = self.dir = None
        self.title, self._in_title = "", False
        self.meta, self.links, self.h1, self.jsonld, self.imgs, self.anchors = {}, [], [], [], [], []
        self._skip, self._in_h1, self._in_ld, self._buf = 0, 0, False, []
        self.words, self.module_scripts, self.app_root = 0, 0, False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.html_count += 1
            self.lang = self.lang or a.get("lang")
            self.dir = self.dir or a.get("dir")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key:
                self.meta.setdefault(key, a.get("content", ""))
        elif tag == "link":
            self.links.append(a)
        elif tag == "h1":
            self._in_h1 += 1
            self.h1.append("")
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "a":
            self.anchors.append(a.get("href", ""))
        elif tag == "div" and a.get("id") in ("root", "app", "__next", "__nuxt") :
            self.app_root = True
        if tag == "script":
            if a.get("type", "").lower() == "application/ld+json":
                self._in_ld, self._buf = True, []
            elif a.get("type", "").lower() == "module":
                self.module_scripts += 1
        if tag in self.SKIP:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self._in_h1 -= 1
        if tag == "script" and self._in_ld:
            self.jsonld.append("".join(self._buf))
            self._in_ld = False
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)
            return
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if self._in_h1 and self.h1:
            self.h1[-1] += data
        self.words += len(re.findall(r"\w+", data, re.UNICODE))


def ld_types(blocks):
    types, errors, items = [], [], []

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if t:
                for x in (t if isinstance(t, list) else [t]):
                    types.append(str(x))
                items.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for raw in blocks:
        try:
            walk(json.loads(raw))
        except ValueError as err:
            errors.append(str(err)[:120])
    return types, errors, items


# ---------------------------------------------------------------- audit
class Audit:
    def __init__(self, base, delay, max_pages, only_pages, out):
        self.base, self.delay, self.max_pages, self.only_pages, self.out = base, delay, max_pages, only_pages, out
        self.findings, self.facts, self.pages, self._last = [], {}, [], 0.0

    def get(self, url, **kw):
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        res = fetch(url, **kw)
        self._last = time.time()
        return res

    def add(self, fid, severity, area, title, detail, evidence=None, ref=None):
        self.findings.append({"id": fid, "severity": severity, "area": area, "title": title, "detail": detail,
                              "evidence": (evidence or [])[:12], "fix": REF.get(ref or area, "")})

    # -- host and redirects
    def check_host(self):
        home = self.get(self.base)
        self.home = home
        if home["status"] != 200:
            self.add("HOME-STATUS", "critical", "technical", "Home page does not answer 200",
                     f"{self.base} answered {home['status'] or home['error']}.")
        final = urllib.parse.urlsplit(home["final_url"])
        self.origin = f"{final.scheme}://{final.netloc}"
        self.host = final.netloc
        self.facts["main_url"] = home["final_url"]
        self.facts["server"] = home["headers"].get("server", "")
        self.facts["cdn"] = "cloudflare" if "cf-ray" in home["headers"] else ""
        if final.scheme != "https":
            self.add("HTTPS", "critical", "technical", "Main address is not https", f"Final URL: {home['final_url']}")

    def check_host_redirects(self):
        bare = self.host[4:] if self.host.startswith("www.") else self.host
        origins = [f"http://{bare}", f"http://www.{bare}", f"https://www.{bare}", f"https://{bare}"]
        inner_path = "/"
        for url in self.only_pages or self.sitemap_urls:
            page = urllib.parse.urlsplit(url)
            if page.netloc == self.host and page.path not in ("", "/"):
                inner_path = page.path
                break
        sample = inner_path + "?utm_source=seo-audit&seo_check=a%2Bb&seo_check=2"
        self.facts["redirect_path_and_query_sample"] = sample
        bad = []
        for origin in origins:
            if origin == f"https://{self.host}":
                continue
            for target in ("/", sample):
                url = origin + target
                expected = f"https://{self.host}" + target
                result = self.get(url)
                hops = [status for status, _ in result["chain"]]
                if result["status"] is None and not hops:
                    break  # An unreachable variant cannot be evaluated for redirects.
                if result["final_url"] != expected or hops not in ([301], [308]) or result["status"] is None:
                    bad.append(f"{url} → {result['final_url']} via {hops}. Expected {expected} in one permanent hop.")
        if bad:
            self.add("HOST-REDIRECTS", "high", "technical", "Host redirects must preserve the path and query in one hop",
                     "Send each HTTP or alternate-host request straight to the canonical HTTPS URL "
                     "with the same path and query.", bad)

    # -- robots.txt
    def check_robots(self):
        r = self.get(self.origin + "/robots.txt")
        body = text_of(r) if r["status"] == 200 else ""
        self.robots = parse_robots(body)
        self.facts["robots_status"] = r["status"]
        if r["status"] != 200:
            self.add("ROBOTS-MISSING", "high", "technical", "No robots.txt", f"/robots.txt answered {r['status']}.")
            return
        if "<html" in body[:500].lower():
            self.add("ROBOTS-HTML", "high", "technical", "robots.txt returns an HTML page",
                     "The server answers /robots.txt with HTML (often a single-page-app fallback).")
        if "BEGIN Cloudflare Managed" in body:
            self.add("ROBOTS-CDN-MANAGED", "medium", "ai", "robots.txt is managed by Cloudflare",
                     "Cloudflare's managed robots.txt can block AI crawlers without the site owner editing anything. "
                     "Decide the AI policy with the owner and turn it off or adjust it in the Cloudflare dashboard.")
        if not self.robots["sitemaps"]:
            self.add("ROBOTS-NO-SITEMAP", "low", "indexing", "robots.txt has no Sitemap line",
                     "Add `Sitemap: https://<host>/sitemap.xml`.")
        self.facts["content_signal"] = [s["value"] for s in self.robots["signals"]]
        if not self.robots["signals"]:
            self.add("ROBOTS-NO-CONTENT-SIGNAL", "info", "ai", "No Content-Signal line",
                     "Optional: state the AI policy, e.g. `Content-Signal: search=yes, ai-input=yes, ai-train=yes` "
                     "(the owner chooses ai-train).")
        if not body.strip():
            self.add("ROBOTS-EMPTY", "medium", "technical", "robots.txt is empty", "Write a full robots.txt.")

    def check_bots(self):
        blocked, live_bad, table = [], [], []
        for name, token, ua, kind in BOTS:
            allowed = robots_allows(self.robots, token, "/")
            row = {"bot": name, "kind": kind, "robots_allows_home": allowed}
            if not allowed:
                blocked.append((name, kind))
            if ua:
                r = self.get(self.home["final_url"], ua=ua)
                row["live_status"] = r["status"]
                row["x_robots_tag"] = r["headers"].get("x-robots-tag", "")
                challenged = r["headers"].get("cf-mitigated") == "challenge" or b"Just a moment" in r["body"][:3000]
                row["challenged"] = challenged
                if r["status"] != 200 or challenged:
                    live_bad.append(f"{name}: {r['status']}{' (challenge page)' if challenged else ''}")
            table.append(row)
        self.facts["bots"] = table
        search_blocked = [n for n, k in blocked if k == "search"]
        ai_blocked = [n for n, k in blocked if k != "search"]
        if search_blocked:
            self.add("ROBOTS-BLOCKS-SEARCH", "critical", "technical", "robots.txt blocks search engines",
                     "These search crawlers may not fetch the home page.", search_blocked)
        if ai_blocked:
            self.add("ROBOTS-BLOCKS-AI", "high", "ai", "robots.txt blocks AI crawlers",
                     "While these are blocked, ChatGPT, Claude, Perplexity or Gemini cannot read or cite the site. "
                     "This is the owner's decision: ask before changing it.", ai_blocked)
        if live_bad:
            self.add("BOTS-LIVE-BLOCKED", "medium", "ai", "Some crawler user agents do not get the page",
                     "Indicative only: a CDN may challenge a spoofed crawler user agent coming from a non-crawler IP. "
                     "Confirm with Search Console URL Inspection and Bing's URL inspection before acting.", live_bad)

    # -- sitemap
    def check_sitemap(self):
        urls, lastmod, alternates, problems = [], 0, 0, []
        candidates = self.robots["sitemaps"] or [self.origin + "/sitemap.xml"]
        queue, seen = list(candidates), set()
        while queue and len(seen) < 6:
            sm = queue.pop(0)
            if sm in seen:
                continue
            seen.add(sm)
            r = self.get(sm)
            body = r["body"]
            if r["status"] != 200:
                problems.append(f"{sm}: {r['status'] or r['error']}")
                continue
            if b"<html" in body[:1000].lower() or b"<!doctype html" in body[:200].lower():
                self.add("SITEMAP-IS-HTML", "critical", "technical", "The sitemap address returns an HTML page",
                         f"{sm} answers 200 with HTML: there is no sitemap (typical single-page-app fallback).")
                continue
            try:
                root = ET.fromstring(body)
            except ET.ParseError as err:
                problems.append(f"{sm}: XML error {err}")
                continue
            tag = root.tag.split("}")[-1]
            if tag == "sitemapindex":
                for loc in root.iter():
                    if loc.tag.endswith("loc") and loc.text:
                        queue.append(loc.text.strip())
            else:
                for u in root:
                    loc = next((c.text.strip() for c in u if c.tag.endswith("loc") and c.text), None)
                    if not loc:
                        continue
                    urls.append(loc)
                    lastmod += any(c.tag.endswith("lastmod") for c in u)
                    alternates += sum(1 for c in u if c.tag.endswith("link"))
        self.sitemap_urls = urls
        self.facts["sitemap_files_read"] = sorted(seen)
        self.facts["sitemap_urls_counted"] = len(urls)
        if problems:
            self.add("SITEMAP-ERRORS", "high", "technical", "Sitemap files that cannot be read", "", problems)
        if not urls:
            if not any(f["id"] == "SITEMAP-IS-HTML" for f in self.findings):
                self.add("SITEMAP-MISSING", "high", "technical", "No sitemap URLs found",
                         "Publish /sitemap.xml with every public page in every language, https only.")
            return
        http = [u for u in urls if u.startswith("http://")]
        other = [u for u in urls if urllib.parse.urlsplit(u).netloc != self.host]
        if http:
            self.add("SITEMAP-HTTP", "high", "technical", "Sitemap lists http:// addresses",
                     f"{len(http)} of {len(urls)} URLs use http://. Behind a proxy, make the app aware of the public "
                     "https scheme and host.", http)
        if other:
            self.add("SITEMAP-OTHER-HOST", "high", "technical", "Sitemap lists another host",
                     f"{len(other)} URLs are not on {self.host}.", other)
        if lastmod < len(urls) * 0.8:
            self.add("SITEMAP-LASTMOD", "low", "indexing", "Sitemap URLs without <lastmod>",
                     f"{len(urls) - lastmod} of {len(urls)} URLs have no lastmod; give each its real last change date.")
        self.facts["sitemap_hreflang_links"] = alternates

    def check_soft404(self):
        junk = "".join(random.choices(string.ascii_lowercase, k=10))
        r = self.get(f"{self.origin}/seo-audit-{junk}-not-a-page")
        self.facts["unknown_url_status"] = r["status"]
        if r["status"] == 200:
            self.add("SOFT-404", "high", "technical", "Unknown addresses answer 200 (soft 404)",
                     "A made-up URL returns 200, so search engines cannot tell real pages from errors. Return a real "
                     "404 status for unknown paths.", [r["final_url"]])

    def check_llms(self):
        r = self.get(self.origin + "/llms.txt")
        ok = r["status"] == 200 and "html" not in r["headers"].get("content-type", "")
        self.facts["llms_txt"] = r["status"] if ok else f"{r['status']} ({r['headers'].get('content-type', '')})"
        if not ok:
            self.add("LLMS-MISSING", "low", "ai", "No /llms.txt",
                     "Optional but cheap: a plain-text summary of the company and its main pages for AI agents, "
                     "generated from the live site.")

    # -- pages
    def pick_pages(self):
        if self.only_pages:
            return self.only_pages
        picked = [self.home["final_url"]]
        pool = [u for u in getattr(self, "sitemap_urls", []) if u.rstrip("/") != self.home["final_url"].rstrip("/")]
        if pool and self.max_pages > 1:
            step = max(1, len(pool) // (self.max_pages - 1))
            picked += pool[::step][: self.max_pages - 1]
        return picked

    def check_pages(self):
        for url in self.pick_pages():
            r = self.get(url)
            p = {"url": url, "status": r["status"], "final_url": r["final_url"], "elapsed": r["elapsed"],
                 "x_robots_tag": r["headers"].get("x-robots-tag", "")}
            self.pages.append(p)
            if r["status"] != 200 or "html" not in r["headers"].get("content-type", "html"):
                continue
            body = text_of(r)
            pp = PageParser()
            try:
                pp.feed(body)
            except Exception:  # noqa: BLE001
                pass
            types, ld_err, ld_items = ld_types(pp.jsonld)
            canon = [l.get("href") for l in pp.links if "canonical" in l.get("rel", "").lower().split()]
            hreflang = {l.get("hreflang"): l.get("href") for l in pp.links
                        if "alternate" in l.get("rel", "").lower().split() and l.get("hreflang")}
            p.update({
                "title": " ".join(pp.title.split()), "description": pp.meta.get("description", ""),
                "robots_meta": pp.meta.get("robots", ""), "canonical": canon, "hreflang": hreflang,
                "html_lang": pp.lang, "html_dir": pp.dir, "html_tags": pp.html_count,
                "h1": [" ".join(h.split()) for h in pp.h1], "words": pp.words, "jsonld_types": sorted(set(types)),
                "jsonld_errors": ld_err, "og": {k: pp.meta.get(k, "") for k in ("og:title", "og:description", "og:image")},
                "generator": pp.meta.get("generator", ""), "viewport": bool(pp.meta.get("viewport")),
                "imgs": len(pp.imgs), "imgs_no_alt": sum(1 for i in pp.imgs if "alt" not in i),
                "email_obfuscation": "/cdn-cgi/l/email-protection" in body,
                "http_links": sum(1 for h in pp.anchors if h.startswith("http://" + self.host)),
                "js_only": pp.words < 80 and (pp.app_root or pp.module_scripts > 0),
                "product_without_offer": any(("Product" in str(i.get("@type"))) and not (i.get("offers") or i.get("review") or i.get("aggregateRating")) for i in ld_items),
            })
        self._page_findings()

    def _page_findings(self):
        ok = [p for p in self.pages if p.get("title") is not None and "words" in p]
        bad_status = [f"{p['url']} → {p['status']}" for p in self.pages if p["status"] != 200]
        if bad_status:
            self.add("PAGE-STATUS", "high", "technical", "Sampled pages that do not answer 200",
                     "Sitemap URLs must answer 200 (or be removed from the sitemap).", bad_status)

        def rows(cond, fmt=lambda p: p["url"]):
            return [fmt(p) for p in ok if cond(p)]

        js = rows(lambda p: p["js_only"], lambda p: f"{p['url']} ({p['words']} words in raw HTML)")
        if js:
            self.add("JS-ONLY-CONTENT", "critical", "technical", "Page text exists only after JavaScript runs",
                     "The raw HTML has almost no text. Most AI crawlers do not run JavaScript, and Google renders it "
                     "later and less reliably. Pre-render or server-render the public pages.", js)
        noindex = rows(lambda p: "noindex" in (p["robots_meta"] + p["x_robots_tag"]).lower())
        if noindex:
            self.add("NOINDEX-IN-SITEMAP", "high", "technical", "Sampled pages carry noindex",
                     "A page in the sitemap should be indexable; either drop the noindex or drop it from the sitemap.", noindex)
        t_missing = rows(lambda p: not p["title"])
        t_long = rows(lambda p: len(p["title"]) > 70, lambda p: f"{len(p['title'])} chars: {p['title']}")
        t_short = rows(lambda p: 0 < len(p["title"]) < 25, lambda p: f"{p['title']} ({p['url']})")
        d_missing = rows(lambda p: not p["description"])
        d_bad = rows(lambda p: p["description"] and not 70 <= len(p["description"]) <= 160,
                     lambda p: f"{len(p['description'])} chars: {p['url']}")
        if t_missing:
            self.add("TITLE-MISSING", "high", "onpage", "Pages without a title", "", t_missing)
        if t_long:
            self.add("TITLE-LONG", "medium", "onpage", "Titles longer than 70 characters",
                     "Keep titles to 70 characters: keyword + place + brand; drop the brand suffix before cutting words.", t_long)
        if t_short:
            self.add("TITLE-SHORT", "medium", "onpage", "Very short or generic titles",
                     "A title should name what the page offers in the words buyers search.", t_short)
        if d_missing:
            self.add("DESC-MISSING", "high", "onpage", "Pages without a meta description",
                     "Write 120–160 character descriptions from real facts, in every language.", d_missing)
        if d_bad:
            self.add("DESC-LENGTH", "low", "onpage", "Meta descriptions outside 70–160 characters", "", d_bad)
        for key, label in (("title", "titles"), ("description", "descriptions")):
            seen = {}
            for p in ok:
                if p[key]:
                    seen.setdefault(p[key], []).append(p["url"])
            dups = [f"\"{k[:60]}\" on {len(v)} pages" for k, v in seen.items() if len(v) > 1]
            if dups:
                self.add(f"DUP-{key.upper()}", "medium", "onpage", f"Duplicate {label}",
                         "Each page needs its own.", dups)
        h1 = rows(lambda p: len(p["h1"]) != 1, lambda p: f"{len(p['h1'])} H1: {p['url']}")
        if h1:
            self.add("H1-COUNT", "medium", "onpage", "Pages without exactly one H1", "", h1)
        multi = rows(lambda p: p["html_tags"] > 1)
        if multi:
            self.add("MULTI-HTML", "medium", "technical", "More than one <html> element",
                     "Usually injected head code wrapped in a second document; parse it as a fragment.", multi)
        no_lang = rows(lambda p: not p["html_lang"])
        if no_lang:
            self.add("HTML-LANG", "medium", "technical", "<html> without lang", "", no_lang)
        no_canon = rows(lambda p: not p["canonical"])
        if no_canon:
            self.add("CANONICAL-MISSING", "medium", "technical", "Pages without a canonical link", "", no_canon)
        off = rows(lambda p: p["canonical"] and urllib.parse.urlsplit(p["canonical"][0]).netloc not in ("", self.host),
                   lambda p: f"{p['url']} → {p['canonical'][0]}")
        if off:
            self.add("CANONICAL-OTHER-HOST", "high", "technical", "Canonical points to another host",
                     "Intended only for syndicated copies; otherwise the page gives its ranking away.", off)
        httpc = rows(lambda p: p["canonical"] and p["canonical"][0].startswith("http://"))
        if httpc:
            self.add("CANONICAL-HTTP", "high", "technical", "Canonical uses http://", "", httpc)
        # hreflang
        multi_lang = [p for p in ok if p["hreflang"]]
        if multi_lang:
            no_x = [p["url"] for p in multi_lang if "x-default" not in p["hreflang"]]
            if no_x:
                self.add("HREFLANG-XDEFAULT", "low", "technical", "hreflang without x-default", "", no_x)
            urls = {p["final_url"].rstrip("/"): p for p in ok}
            nonrecip = []
            for p in multi_lang:
                for lang, href in p["hreflang"].items():
                    other = urls.get((href or "").rstrip("/"))
                    if other and other is not p and p["final_url"].rstrip("/") not in [h.rstrip("/") for h in other["hreflang"].values() if h]:
                        nonrecip.append(f"{p['url']} → {href} ({lang}) is not linked back")
            if nonrecip:
                self.add("HREFLANG-RECIPROCAL", "medium", "technical", "hreflang links not reciprocal", "", nonrecip)
            if not self.facts.get("sitemap_hreflang_links") and self.sitemap_urls:
                langs = {l for p in multi_lang for l in p["hreflang"] if l != "x-default"}
                self.facts["languages_seen"] = sorted(langs)
        # structured data
        home = ok[0] if ok else None
        if home is not None:
            org = {"Organization", "LocalBusiness", "Corporation", "Store", "OnlineStore", "ProfessionalService"}
            if not org & set(home["jsonld_types"]) and not any(t.endswith("Business") for t in home["jsonld_types"]):
                self.add("SCHEMA-ORG-MISSING", "high", "schema", "Home page has no Organization / LocalBusiness markup",
                         "Add JSON-LD with legal name, alternate names, logo, address, phone, sameAs profiles.")
            if "WebSite" not in home["jsonld_types"]:
                self.add("SCHEMA-WEBSITE-MISSING", "low", "schema", "Home page has no WebSite markup",
                         "WebSite name/alternateName controls the site name Google shows.")
        none = rows(lambda p: not p["jsonld_types"])
        if none and len(none) == len(ok):
            self.add("SCHEMA-NONE", "high", "schema", "No structured data on any sampled page", "", none)
        errs = rows(lambda p: p["jsonld_errors"], lambda p: f"{p['url']}: {p['jsonld_errors'][0]}")
        if errs:
            self.add("SCHEMA-PARSE", "high", "schema", "JSON-LD that does not parse", "", errs)
        prod = rows(lambda p: p["product_without_offer"])
        if prod:
            self.add("SCHEMA-PRODUCT-NO-OFFER", "high", "schema", "Product markup without offers, review or rating",
                     "Google rejects Product items without one of these. Output Product only where a price is shown.", prod)
        faq_pages = sum(1 for p in ok if "FAQPage" in p["jsonld_types"])
        self.facts["pages_with_faq_markup"] = f"{faq_pages} of {len(ok)}"
        if ok and faq_pages == 0:
            self.add("FAQ-NONE", "medium", "ai", "No visible Q&A with FAQPage markup",
                     "Answer engines quote short, self-contained answers. Add 3–5 real buyer questions to key pages, "
                     "answered in 2–3 factual sentences, with FAQPage markup built from the visible block.")
        og = rows(lambda p: not p["og"]["og:title"] or not p["og"]["og:image"])
        if og:
            self.add("OG-MISSING", "low", "onpage", "Pages without Open Graph title/image",
                     "Shared links (WhatsApp, LinkedIn, X) show no preview.", og)
        alt = rows(lambda p: p["imgs_no_alt"], lambda p: f"{p['imgs_no_alt']}/{p['imgs']} images without alt: {p['url']}")
        if alt:
            self.add("IMG-ALT", "low", "onpage", "Images without an alt attribute",
                     "Real alt text for content images; alt=\"\" for decorative ones.", alt)
        obf = rows(lambda p: p["email_obfuscation"])
        if obf:
            self.add("CDN-EMAIL-OBFUSCATION", "high", "technical", "CDN e-mail obfuscation rewrites mailto links",
                     "Crawlers follow the rewritten links to 404 addresses. Turn off Email Address Obfuscation.", obf)
        httpl = rows(lambda p: p["http_links"], lambda p: f"{p['http_links']} http:// links: {p['url']}")
        if httpl:
            self.add("HTTP-LINKS", "medium", "technical", "Internal links that use http://", "", httpl)
        gen = sorted({p["generator"] for p in ok if p["generator"]})
        if gen:
            self.add("GENERATOR-LEAK", "info", "technical", "Platform/version announced in a generator tag",
                     "Harmless for SEO; hide version numbers if security reviews ask for it.", gen)
        vp = rows(lambda p: not p["viewport"])
        if vp:
            self.add("NO-VIEWPORT", "high", "speed", "Pages without a mobile viewport tag", "", vp)
        slow = rows(lambda p: p["elapsed"] > 1.5, lambda p: f"{p['elapsed']} s: {p['url']}")
        if slow:
            self.add("SLOW-RESPONSE", "medium", "speed", "Slow HTML responses (> 1.5 s from this location)",
                     "Check the server build time from inside the server and consider CDN HTML caching for anonymous "
                     "visitors.", slow)

    # -- output
    def run(self):
        self.check_host()
        if self.home["status"] is None:
            return self.write()
        self.check_robots()
        self.check_bots()
        if not self.only_pages:
            self.check_sitemap()
            self.check_soft404()
            self.check_llms()
        else:
            self.sitemap_urls = []
        self.check_host_redirects()
        self.check_pages()
        return self.write()

    def write(self):
        os.makedirs(self.out, exist_ok=True)
        self.findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["area"], f["id"]))
        data = {"site": self.base, "audited_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "facts": self.facts, "findings": self.findings, "pages": self.pages}
        with open(os.path.join(self.out, "report.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, default=str)
        counts = {s: sum(1 for f in self.findings if f["severity"] == s) for s in SEVERITY_ORDER}
        lines = [f"# SEO / AEO / GEO audit: {self.base}", "",
                 f"Audited {data['audited_at']} · {len(self.pages)} pages sampled · "
                 + " · ".join(f"{n} {s}" for s, n in counts.items() if n), "", "## Key facts", ""]
        for k, v in self.facts.items():
            if k != "bots":
                lines.append(f"- **{k}**: {v}")
        if self.facts.get("bots"):
            lines += ["", "## Crawler access", "", "| Crawler | Kind | robots.txt allows / | Live status |", "|---|---|---|---|"]
            for b in self.facts["bots"]:
                live = b.get("live_status", "robots.txt token only")
                if b.get("challenged"):
                    live = f"{live} (challenge)"
                lines.append(f"| {b['bot']} | {b['kind']} | {'yes' if b['robots_allows_home'] else '**no**'} | {live} |")
        lines += ["", "## Findings (most severe first)", ""]
        for f in self.findings:
            lines.append(f"### [{f['severity'].upper()}] {f['title']} `{f['id']}`")
            if f["detail"]:
                lines.append(f["detail"])
            for e in f["evidence"]:
                lines.append(f"- {e}")
            if f["fix"]:
                lines.append(f"\nHow to fix: `{f['fix']}`")
            lines.append("")
        lines += ["## Pages sampled", "", "| URL | Status | Words | Title chars | Desc chars | H1 | JSON-LD |", "|---|---|---|---|---|---|---|"]
        for p in self.pages:
            lines.append(f"| {p['url']} | {p['status']} | {p.get('words', '')} | {len(p.get('title') or '')} | "
                         f"{len(p.get('description') or '')} | {len(p.get('h1') or [])} | {', '.join(p.get('jsonld_types') or [])} |")
        lines += ["", "## Manual checks this script cannot do", "",
                  "- Google Search Console: performance (28 days), page indexing reasons, sitemaps, Core Web Vitals, "
                  "enhancements (product snippets, merchant listings), Generative AI features report.",
                  "- Bing Webmaster Tools: sitemap, SEO recommendations, AI Performance (Copilot citations).",
                  "- PageSpeed Insights (mobile) on home, a category and a detail page: field data, LCP element, "
                  "Agentic Browsing audit.",
                  "- Rich Results Test / validator.schema.org on 2–3 pages per language.",
                  "- Brand search on Google, Bing and DuckDuckGo; ask ChatGPT / Perplexity / Gemini about the business.",
                  "- Business facts consistent on the site, Google Business Profile, LinkedIn and partner listings."]
        with open(os.path.join(self.out, "report.md"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="website address, e.g. https://example.com")
    ap.add_argument("--max-pages", type=int, default=20, help="pages to sample from the sitemap (default 20)")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1.0)")
    ap.add_argument("--pages", nargs="+", help="check only these page URLs (re-verification after fixes)")
    ap.add_argument("--out", help="output folder (default ./seo-audit-<host>-<date>)")
    args = ap.parse_args(argv)
    url = args.url if "://" in args.url else "https://" + args.url
    host = urllib.parse.urlsplit(url).netloc
    out = args.out or f"seo-audit-{host}-{dt.date.today().isoformat()}"
    data = Audit(url, max(args.delay, 0.3), max(1, min(args.max_pages, 200)), args.pages, out).run()
    counts = {}
    for f in data["findings"]:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    print(f"{len(data['pages'])} pages checked; findings: {counts or 'none'}")
    print(f"report: {os.path.join(out, 'report.md')}  data: {os.path.join(out, 'report.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
