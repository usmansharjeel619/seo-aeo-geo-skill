"""Generate /llms.txt from the live site (sitemap + page titles/descriptions), grouped by section.

Honest status (2026): no major AI search engine has said it reads llms.txt and server logs show almost no fetches.
It is cheap and harmless and some agent/coding tools read it, so generate it only as an optional extra.
"""
import urllib.parse

from . import robots as robotsmod, sitemap as sitemapmod
from .net import Fetcher, is_html, text_of
from .page import Page


def build(url, facts=None, max_pages=40, fetcher=None):
    f = fetcher or Fetcher(delay=0.8)
    base = url if "://" in url else "https://" + url
    home = f.get(base)
    parts = urllib.parse.urlsplit(home["final_url"])
    origin = f"{parts.scheme}://{parts.netloc}"
    hp = Page(home["final_url"], text_of(home), home["headers"]) if home["status"] == 200 else None
    rb = f.get(origin + "/robots.txt")
    rules = robotsmod.parse(text_of(rb) if rb["status"] == 200 else "")
    sm = sitemapmod.read(f, rules["sitemaps"] or [origin + "/sitemap.xml"], max_files=10)
    urls = [u["loc"] for u in sm["urls"]]
    lang = (hp.lang or "en")[:2] if hp else "en"
    # prefer the site's main language; other languages get one line each
    def is_other_lang(u):
        seg = urllib.parse.urlsplit(u).path.strip("/").split("/")[0]
        return len(seg) == 2 and seg != lang or (len(seg) == 5 and seg[2] in "-_")
    main_urls = [u for u in urls if not is_other_lang(u)]
    picked = sitemapmod.sample(main_urls, max_pages, first=home["final_url"])
    sections = {}
    for u in picked[1:]:
        r = f.get(u)
        if r["status"] != 200 or not is_html(r):
            continue
        pg = Page(r["final_url"], text_of(r), r["headers"])
        if pg.noindex:
            continue
        seg = urllib.parse.urlsplit(u).path.strip("/").split("/")[0] or "pages"
        title = pg.title.split(" | ")[0].split(" – ")[0].strip() or (pg.h1[0] if pg.h1 else "") or u
        sections.setdefault(seg, []).append((title, u, pg.description))
    facts = facts or {}
    name = facts.get("name") or (hp.og.get("og:site_name") if hp else "") or (hp.title.split("|")[-1].strip() if hp else parts.netloc)
    summary = facts.get("summary") or (hp.description if hp else "")
    lines = [f"# {name}", "", f"> {summary}", ""]
    for k in ("legal_name", "address", "phone", "email", "registration", "founded", "areas_served"):
        if facts.get(k):
            lines.append(f"- {k.replace('_', ' ').capitalize()}: {facts[k]}")
    if facts.get("how_to_buy"):
        lines.append(f"- How to buy or start: {facts['how_to_buy']}")
    if any(facts.get(k) for k in ("legal_name", "address", "phone", "email", "how_to_buy")):
        lines.append("")
    singles = [it for seg, items in sections.items() if len(items) < 2 for it in items]
    sections = {seg: items for seg, items in sections.items() if len(items) >= 2}
    if singles:
        sections["pages"] = singles
    for seg, items in sorted(sections.items(), key=lambda kv: (kv[0] == "pages", -len(kv[1]))):
        lines.append(f"## {seg.replace('-', ' ').replace('_', ' ').capitalize()}")
        for title, u, desc in items[:15]:
            lines.append(f"- [{title}]({u})" + (f": {desc}" if desc else ""))
        lines.append("")
    others = sorted({urllib.parse.urlsplit(u).path.strip('/').split('/')[0] for u in urls if is_other_lang(u)})
    if others:
        lines += ["## Other languages", ""] + [f"- [{o}]({origin}/{o}/)" for o in others] + [""]
    return "\n".join(lines).rstrip() + "\n"


def check(text):
    """Basic structure check (Lighthouse's llms.txt audit wants an H1 and markdown links)."""
    issues = []
    if not text.lstrip().startswith("# "):
        issues.append("first line must be an H1 (# Name)")
    if "](" not in text:
        issues.append("no markdown links")
    if len(text) < 200:
        issues.append("very short")
    return issues
