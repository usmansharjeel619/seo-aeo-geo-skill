"""Bounded, polite crawl of internal links: click depth, orphan pages, broken links, redirect chains, weak pages.

It obeys robots.txt (the `*` group), stays on one host, follows only HTML links, and stops at --max-pages.
It is a sample of the site's link graph, not a full crawl; for very large sites use a dedicated crawler.
"""
import collections
import datetime as dt
import urllib.parse

from . import robots as robotsmod, sitemap as sitemapmod
from .findings import Findings, scores
from .net import Fetcher, is_html, normalize, same_site, text_of
from .page import Page

SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".svg", ".pdf", ".zip", ".mp4", ".mp3", ".css", ".js",
            ".xml", ".json", ".ico", ".woff", ".woff2", ".ttf", ".doc", ".docx", ".xls", ".xlsx")
PAGINATION_KEYS = {"page", "p", "paged", "pg", "pagenum", "page_no", "start", "offset"}
GENERIC_ANCHORS = {"click here", "here", "read more", "more", "learn more", "link", "this", "details", "go",
                   "اضغط هنا", "المزيد", "اقرأ المزيد"}


class Crawl:
    def __init__(self, url, max_pages=60, delay=1.0, fetcher=None, include_query=False):
        self.start = url if "://" in url else "https://" + url
        self.max_pages, self.include_query = max_pages, include_query
        self.f = fetcher or Fetcher(delay=delay, budget=max_pages * 3 + 50)
        self.F = Findings()
        self.skipped_query = 0

    def _clean(self, u):
        n = normalize(u)
        if not n:
            return None
        p = urllib.parse.urlsplit(n)
        if p.path.lower().endswith(SKIP_EXT):
            return None
        if not self.include_query and p.query:
            keys = {kv.split("=", 1)[0].lower() for kv in p.query.split("&") if kv}
            if not keys <= PAGINATION_KEYS:  # follow ?page=2 style pagination, skip filters and sorts
                self.skipped_query += 1
                return None
        return n

    def run(self):
        home = self.f.get(self.start)
        origin = urllib.parse.urlsplit(home["final_url"])
        self.host = origin.netloc
        base = f"{origin.scheme}://{origin.netloc}"
        rb = self.f.get(base + "/robots.txt")
        rules = robotsmod.parse(text_of(rb) if rb["status"] == 200 else "")
        sm = sitemapmod.read(self.f, rules["sitemaps"] or [base + "/sitemap.xml"], max_files=10)
        sitemap_urls = {normalize(u["loc"]) for u in sm["urls"]}

        depth = {normalize(home["final_url"]): 0}
        queue = collections.deque([normalize(home["final_url"])])
        pages, inlinks, body_inlinks, edges, anchors = {}, collections.Counter(), collections.Counter(), [], {}
        broken, redirects, blocked = [], [], []
        status_cache = {}
        while queue and len(pages) < self.max_pages:
            url = queue.popleft()
            if not robotsmod.allows(rules, "*", url):
                blocked.append(url)
                continue
            r = self.f.get(url)
            status_cache[url] = r
            rec = {"url": url, "status": r["status"], "depth": depth[url], "redirects": len(r["chain"]),
                   "final_url": r["final_url"]}
            pages[url] = rec
            if r["status"] != 200 or not is_html(r):
                continue
            pg = Page(r["final_url"], text_of(r), r["headers"])
            rec.update({"title": pg.title, "words": pg.words, "noindex": pg.noindex,
                        "canonical": pg.canonicals[0] if pg.canonicals else ""})
            out = 0
            for a in pg.anchors:
                if not same_site(a["href"], self.host):
                    continue
                t = self._clean(a["href"])
                if not t or t == url:
                    continue
                out += 1
                edges.append((url, t))
                inlinks[t] += 1
                label = a["text"] or a.get("img_alt", "") or a.get("aria", "") or a.get("title", "")
                anchors.setdefault(t, collections.Counter())[label.lower()[:60]] += 1
                if "nofollow" in a["rel"]:
                    rec.setdefault("nofollow_internal", 0)
                    rec["nofollow_internal"] += 1
                if t not in depth:
                    depth[t] = depth[url] + 1
                    queue.append(t)
            rec["outlinks"] = out
        # status of linked-but-uncrawled targets (capped)
        linked = [t for t in inlinks if t not in pages and robotsmod.allows(rules, "*", t)][: max(20, self.max_pages // 2)]
        for t in linked:
            status_cache[t] = self.f.head_or_get(t)
        for t, r in status_cache.items():
            srcs = sorted({s for s, d in edges if d == t})[:3]
            if r["status"] is None or r["status"] >= 400:
                broken.append(f"{t} → {r['status'] or r['error']} (from {', '.join(srcs) or 'start'})")
            elif r["chain"] and srcs:
                hops = " → ".join(str(c[0]) for c in r["chain"])
                redirects.append(f"{t} → {r['final_url']} [{hops}] (from {', '.join(srcs)})")
        crawled_ok = {u for u, p in pages.items() if p["status"] == 200}
        k = lambda u: u.rstrip("/")  # noqa: E731 - trailing-slash twins count as the same page here
        linked_keys = {k(u) for u in inlinks} | {k(u) for u in depth}
        sitemap_keys = {k(u) for u in sitemap_urls if u}
        orphans = sorted(u for u in sitemap_urls if u and k(u) not in linked_keys)
        deep = sorted((f"depth {p['depth']}: {u}" for u, p in pages.items() if p["depth"] > 3), key=str)
        dead_end = sorted(u for u, p in pages.items() if p.get("outlinks") == 0 and p["status"] == 200)
        generic = sorted({f"'{txt}' → {t}" for t, c in anchors.items() for txt in c if txt in GENERIC_ANCHORS})[:20]
        empty_anchor = sorted({t for t, c in anchors.items() if "" in c})[:20]
        not_in_sitemap = sorted(u for u in crawled_ok if sitemap_urls and k(u) not in sitemap_keys
                                and not pages[u].get("noindex") and pages[u]["redirects"] == 0)
        weak = sorted(((inlinks[u], u) for u in crawled_ok if k(u) in sitemap_keys), key=lambda x: x[0])[:10]

        F = self.F
        if broken:
            F.add("CRAWL-BROKEN-LINKS", "high", "links", "Broken internal links", "", broken)
        if redirects:
            F.add("CRAWL-LINKS-TO-REDIRECTS", "low", "links", "Internal links that go through redirects",
                  "Point links at the final URL.", redirects)
        if orphans and len(depth) < self.max_pages and not self.skipped_query:
            F.add("CRAWL-ORPHANS", "medium", "links", "Sitemap pages no crawled page links to (orphan candidates)",
                  f"The crawl reached {len(pages)} pages and found no link to these. Link them from a related page "
                  "or category; orphan pages are crawled rarely and rank weakly.", orphans)
        elif orphans:
            why = (f"The crawl stopped at {self.max_pages} pages, so these may be linked deeper. Raise --max-pages to "
                   "confirm.") if len(depth) >= self.max_pages else (
                   f"{self.skipped_query} links with filter/sort query strings were not followed, so these may be "
                   "reachable only through them. Check by hand.")
            F.add("CRAWL-ORPHANS-UNSURE", "info", "links", "Sitemap pages not reached by the crawl", why, orphans)
        if deep:
            F.add("CRAWL-DEEP", "medium", "links", "Pages more than 3 clicks from the home page",
                  "Important pages should be reachable in 3 clicks; add links from categories or hubs.", deep)
        if dead_end:
            F.add("CRAWL-DEAD-ENDS", "low", "links", "Pages without internal links out", "", dead_end)
        if generic:
            F.add("CRAWL-GENERIC-ANCHORS", "low", "links", "Generic anchor text",
                  "Anchor text tells engines what the target is about: use descriptive words.", generic)
        if empty_anchor:
            F.add("CRAWL-EMPTY-ANCHORS", "low", "links", "Links with no text (image or icon links without alt/aria)",
                  "Give image links alt text or an aria-label so crawlers and AI agents know the target.", empty_anchor)
        if not_in_sitemap:
            F.add("CRAWL-NOT-IN-SITEMAP", "low", "indexing", "Indexable pages missing from the sitemap", "",
                  not_in_sitemap)
        if blocked:
            F.add("CRAWL-BLOCKED", "info", "technical", "Linked pages blocked by robots.txt", "", blocked[:20])
        return {"tool": "crawl", "site": self.start, "crawled_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "requests": self.f.count, "pages_crawled": len(pages), "edges": len(edges),
                "sitemap_urls": len(sitemap_urls), "scores": scores(F.items), "findings": F.sorted(),
                "weakest_linked_sitemap_pages": [{"inlinks": n, "url": u} for n, u in weak],
                "pages": sorted(pages.values(), key=lambda p: (p["depth"], p["url"]))}
