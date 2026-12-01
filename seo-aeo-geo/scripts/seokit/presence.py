"""Outside view of the site and brand from free, keyless public datasets (one polite request per service):

- Common Crawl: is the site in the open web corpus most LLMs are trained on, and what status did CCBot get?
- Wayback Machine: first and latest capture (domain age and history).
- Wikidata: is there an entity for the brand, and does it point to this website (official website, P856)?
"""
import datetime as dt
import json
import urllib.parse

from .findings import Findings, scores
from .net import raw_fetch

UA = "seo-aeo-geo-skill/2.0 (+https://github.com/usmansharjeel619/seo-aeo-geo-skill)"


def _json(url, timeout=40):
    r = raw_fetch(url, ua=UA, timeout=timeout, extra_headers={"Accept": "application/json"})
    if r["status"] != 200:
        return r["status"], None
    body = r["body"].decode("utf-8", "replace").strip()
    try:
        return 200, json.loads(body)
    except ValueError:
        # CDX endpoints answer newline-delimited JSON
        try:
            return 200, [json.loads(line) for line in body.splitlines() if line.strip()]
        except ValueError:
            return 200, None


def common_crawl(host, crawls=2):
    """Captures of the domain in the latest Common Crawl index(es). 404 from the index means no captures."""
    st, coll = _json("https://index.commoncrawl.org/collinfo.json")
    if not coll:
        return {"not_measured": f"Common Crawl index unavailable ({st})"}
    bare = host.lower()[4:] if host.lower().startswith("www.") else host.lower()
    q = urllib.parse.urlencode({"url": bare, "matchType": "domain", "output": "json", "fl": "url,status,timestamp",
                                "limit": "200"})
    out = {"crawls_checked": [], "captures": 0, "status_counts": {}}
    for c in coll[:crawls]:
        for _attempt in range(2):
            st, rows = _json(f"{c['cdx-api']}?{q}", timeout=90)
            if st is None or st < 500:
                break
        if st == 404:
            out["crawls_checked"].append(f"{c['id']}: 0")
            continue
        if st != 200 or rows is None:
            out["crawls_checked"].append(f"{c['id']}: not measured ({st})")
            continue
        if isinstance(rows, dict):
            rows = [rows]
        out["crawls_checked"].append(f"{c['id']}: {len(rows)}")
        out["captures"] += len(rows)
        for r in rows:
            k = str(r.get("status", "?"))
            out["status_counts"][k] = out["status_counts"].get(k, 0) + 1
    if all("not measured" in x for x in out["crawls_checked"]):
        return {"not_measured": "Common Crawl index timed out", "crawls_checked": out["crawls_checked"]}
    out["crawl"] = coll[0]["id"]
    return out


def wayback(host):
    q = urllib.parse.urlencode({"url": host, "output": "json", "fl": "timestamp,statuscode", "limit": "1"})
    st, first = _json(f"https://web.archive.org/cdx/search/cdx?{q}")
    st2, last = _json(f"https://web.archive.org/cdx/search/cdx?{q}&limit=-1".replace("limit=1&", ""))
    out = {}
    if first and len(first) > 1:
        out["first_capture"] = first[1][0][:8]
    if last and len(last) > 1:
        out["latest_capture"] = last[-1][0][:8]
    return out or {"not_measured": f"Wayback unavailable ({st})"}


def wikidata(brand, host):
    if not brand:
        return {"not_measured": "no brand name given (--brand)"}
    q = urllib.parse.urlencode({"action": "wbsearchentities", "search": brand, "language": "en", "format": "json",
                                "limit": "5", "type": "item"})
    st, data = _json(f"https://www.wikidata.org/w/api.php?{q}")
    if not data:
        return {"not_measured": f"Wikidata unavailable ({st})"}
    hits = data.get("search", [])
    out = {"candidates": [{"id": h["id"], "label": h.get("label"), "description": h.get("description", "")} for h in hits]}
    if not hits:
        return out
    ids = "|".join(h["id"] for h in hits)
    st, ent = _json("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "wbgetentities", "ids": ids, "props": "claims|sitelinks", "format": "json"}))
    bare = host.lower().removeprefix("www.") if hasattr(str, "removeprefix") else host.lower().replace("www.", "", 1)
    for qid, e in (ent or {}).get("entities", {}).items():
        sites = [c["mainsnak"].get("datavalue", {}).get("value", "") for c in e.get("claims", {}).get("P856", [])]
        if any(bare in s.lower() for s in sites):
            out["match"] = {"id": qid, "official_website": sites, "wikipedia": sorted(e.get("sitelinks", {}))[:5]}
    return out


def run(url, brand=None, services=("commoncrawl", "wayback", "wikidata")):
    host = urllib.parse.urlsplit(url if "://" in url else "https://" + url).netloc
    F, out = Findings(), {"tool": "presence", "host": host, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    if "commoncrawl" in services:
        cc = common_crawl(host)
        out["common_crawl"] = cc
        if cc.get("captures") == 0:
            F.add("CC-ABSENT", "medium", "ai", "The site is not in the latest Common Crawl",
                  f"No captures for {host} in {', '.join(cc.get('crawls_checked', []))}. Many LLMs learn the web from Common Crawl; a "
                  "missing site is less likely to be 'known' by models. Allow CCBot (if the owner agrees to AI "
                  "training) and earn links so the crawl finds it.", who="owner", pillars=("geo",))
        elif cc.get("captures", 0) < 20 and "not_measured" not in cc:
            F.add("CC-LOW", "low", "ai", f"Only {cc['captures']} page(s) of the site in the last Common Crawls",
                  f"{', '.join(cc.get('crawls_checked', []))}. Models trained on Common Crawl barely see this site. "
                  "Allow CCBot if the owner accepts AI training, and earn links from sites Common Crawl visits often.",
                  who="owner", pillars=("geo",))
        if cc.get("status_counts"):
            bad = sum(v for k, v in cc["status_counts"].items() if not str(k).startswith(("2", "3")))
            if bad > 0.3 * cc["captures"]:
                F.add("CC-ERRORS", "low", "ai", "Common Crawl got many errors from the site",
                      f"Status counts: {cc['status_counts']}", pillars=("geo",))
    if "wayback" in services:
        out["wayback"] = wayback(host)
    if "wikidata" in services:
        wd = wikidata(brand, host)
        out["wikidata"] = wd
        if brand and "not_measured" not in wd and not wd.get("match"):
            F.add("NO-WIKIDATA-ENTITY", "low", "trust", "No Wikidata entity links to this website",
                  "Knowledge graphs (Google's included) and LLMs use Wikidata. If the business is notable (press, "
                  "registrations, awards), create or fix its Wikidata item with the official website (P856) and "
                  "identifiers - with real, citable sources only.", [c["label"] + " " + c["id"] for c in wd.get("candidates", [])],
                  who="owner", pillars=("aeo", "geo"))
    out["findings"], out["scores"] = F.sorted(), scores(F.items)
    return out
