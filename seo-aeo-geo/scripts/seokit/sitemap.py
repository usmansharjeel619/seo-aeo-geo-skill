"""Read sitemaps (index, urlset, gzip, hreflang alternates, images) without crawling the site."""
import urllib.parse
import xml.etree.ElementTree as ET


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _loc(raw, base):
    """Absolute, percent-encoded URL from a <loc>; relative values are resolved and reported."""
    from .net import iri_to_uri
    raw = (raw or "").strip()
    try:
        return iri_to_uri(urllib.parse.urljoin(base, raw)), not raw.lower().startswith(("http://", "https://"))
    except ValueError:
        return None, True


def read(fetcher, start_urls, max_files=25, max_urls=50000):
    """Returns dict(urls=[{loc, lastmod, alternates:{lang:url}, images:int}], files=[...], problems=[...]).
    Reads XML sitemaps and sitemap indexes (gzip too), plain-text sitemaps, and RSS/Atom feeds, as Google does."""
    urls, files, problems, queue, seen = [], [], [], list(start_urls), set()
    relative = []
    while queue and len(seen) < max_files and len(urls) < max_urls:
        sm = queue.pop(0).strip()
        if sm in seen:
            continue
        seen.add(sm)
        r = fetcher.get(sm, max_bytes=52_428_800)  # sitemaps may be up to 50 MB uncompressed
        info = {"url": sm, "status": r["status"], "type": "", "count": 0, "content_type": r["headers"].get("content-type", "")}
        files.append(info)
        body = r["body"]
        if r["status"] != 200:
            problems.append({"id": "SITEMAP-STATUS", "detail": f"{sm} answered {r['status'] or r['error']}"})
            continue
        if r.get("truncated"):
            problems.append({"id": "SITEMAP-TOO-BIG", "detail": f"{sm} is larger than 50 MB (the sitemap limit)"})
        head = body[:1000].lower()
        if b"<html" in head or b"<!doctype html" in head:
            problems.append({"id": "SITEMAP-IS-HTML", "detail": f"{sm} answers 200 with an HTML page, not XML"})
            info["type"] = "html"
            continue
        if not body.lstrip().startswith(b"<"):
            # plain-text sitemap: one URL per line
            info["type"] = "text"
            for line in body.decode("utf-8", "replace").splitlines():
                line = line.strip().lstrip("\ufeff")
                if line.startswith(("http://", "https://")):
                    loc, _ = _loc(line, sm)
                    if loc:
                        urls.append({"loc": loc, "lastmod": None, "alternates": {}, "images": 0, "file": sm})
                        info["count"] += 1
            if not info["count"]:
                problems.append({"id": "SITEMAP-XML", "detail": f"{sm}: neither XML nor a list of URLs"})
            continue
        try:
            root = ET.fromstring(body)
        except ET.ParseError as err:
            problems.append({"id": "SITEMAP-XML", "detail": f"{sm}: XML error {err}"})
            continue
        kind = _local(root.tag)
        info["type"] = kind
        if kind == "sitemapindex":
            for node in root:
                raw = next((c.text for c in node if _local(c.tag) == "loc" and c.text), None)
                if raw:
                    loc, rel = _loc(raw, sm)
                    if rel:
                        relative.append(raw.strip())
                    if loc:
                        queue.append(loc)
                        info["count"] += 1
        elif kind == "urlset":
            for node in root:
                loc, lastmod, alts, imgs = None, None, {}, 0
                for c in node:
                    t = _local(c.tag)
                    if t == "loc" and c.text:
                        loc, rel = _loc(c.text, sm)
                        if rel:
                            relative.append(c.text.strip())
                    elif t == "lastmod" and c.text:
                        lastmod = c.text.strip()
                    elif t == "link" and c.get("rel") == "alternate" and c.get("hreflang"):
                        alts[c.get("hreflang").lower()] = c.get("href")
                    elif t == "image":
                        imgs += 1
                if loc:
                    urls.append({"loc": loc, "lastmod": lastmod, "alternates": alts, "images": imgs, "file": sm})
                    info["count"] += 1
        elif kind in ("rss", "feed"):
            # RSS 2.0 <item><link> / Atom <entry><link href>
            for node in root.iter():
                t = _local(node.tag)
                if t == "item":
                    link = next((c.text for c in node if _local(c.tag) == "link" and c.text), None)
                    date = next((c.text for c in node if _local(c.tag) in ("pubDate", "updated") and c.text), None)
                elif t == "entry":
                    link = next((c.get("href") for c in node if _local(c.tag) == "link" and c.get("href")
                                 and c.get("rel", "alternate") == "alternate"), None)
                    date = next((c.text for c in node if _local(c.tag) in ("updated", "published") and c.text), None)
                else:
                    continue
                if link:
                    loc, _ = _loc(link, sm)
                    if loc:
                        urls.append({"loc": loc, "lastmod": (date or "").strip() or None, "alternates": {}, "images": 0,
                                     "file": sm})
                        info["count"] += 1
        else:
            problems.append({"id": "SITEMAP-ROOT", "detail": f"{sm}: unexpected root element <{kind}>"})
    if relative:
        problems.append({"id": "SITEMAP-RELATIVE", "detail": f"{len(relative)} <loc> values are not full URLs "
                         f"(e.g. {relative[0][:80]}); the protocol requires absolute URLs"})
    if queue:
        problems.append({"id": "SITEMAP-NOT-ALL-READ", "detail": f"{len(queue)} more sitemap files not read (cap {max_files})"})
    return {"urls": urls, "files": files, "problems": problems}


def sample(urls, n, first=None):
    """An evenly spread sample of n URLs, always including `first` (usually the home page) and one URL per
    top-level section, so templates (product, category, article) are all represented."""
    picked = [first] if first else []
    if n <= len(picked):
        return picked[:n]
    pool = [u for u in urls if not first or u.rstrip("/") != first.rstrip("/")]
    by_section = {}
    for u in pool:
        seg = urllib.parse.urlsplit(u).path.strip("/").split("/")
        key = seg[0] if seg and seg[0] else ""
        if len(key) == 2 and len(seg) > 1:  # language prefix like /ar/ or /en/
            key = seg[1]
        by_section.setdefault(key, []).append(u)
    for sec in sorted(by_section, key=lambda k: -len(by_section[k])):
        if len(picked) >= n:
            break
        picked.append(by_section[sec][0])
    rest = [u for u in pool if u not in picked]
    need = n - len(picked)
    if rest and need > 0:
        step = max(1, len(rest) // need)
        picked += rest[::step][:need]
    return picked[:n]
