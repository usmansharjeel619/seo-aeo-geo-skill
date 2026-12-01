#!/usr/bin/env python3
"""seo.py: the SEO / AEO / GEO toolkit of the seo-aeo-geo skill. Python 3.9+, standard library only
(Playwright optional for `render` and the speed fallback).

  seo.py run URL [--brand NAME] [--competitors URL ...] [--facts facts.json] [--gsc Queries.csv] [--out DIR]
        everything below in one go, then report.md / report.html / plan.json

  seo.py audit URL          site audit: host, robots, AI crawlers, sitemap, errors, sampled pages, schema, content
  seo.py crawl URL          internal link graph: depth, orphans, broken links, redirects
  seo.py render URL         raw HTML vs rendered page, phone lab metrics (Playwright)
  seo.py speed URL ...      Core Web Vitals: CrUX field data + PageSpeed (GOOGLE_API_KEY), Playwright fallback
  seo.py content URL [--competitors URL ...]   answer-engine content score per page + gap vs competitor pages
  seo.py schema URL|FILE    validate JSON-LD against Google's rich-result requirements
  seo.py schema-gen facts.json                 Organization/LocalBusiness + WebSite JSON-LD from confirmed facts
  seo.py robots URL [--test PATH ...]          show who robots.txt allows; test paths against it
  seo.py robots-gen --sitemap URL [--no-ai-train] [--no-ai-search] [--disallow PATH ...]
  seo.py llms URL [--facts facts.json]         draft /llms.txt from the live site
  seo.py presence URL --brand NAME             Common Crawl, Wayback, Wikidata
  seo.py gsc Queries.csv [--brand TERM ...]    striking-distance queries, CTR gaps, questions, cannibalisation
  seo.py citations template --prompts FILE | citations score panel.csv   AI answer panel (mention/citation rates)
  seo.py logs access.log    which crawlers really visit (IP-verified), AI referrals
  seo.py indexnow --key KEY --urls FILE [--send]   announce changed URLs (dry run by default)
  seo.py compare OLD.json NEW.json             before/after
  seo.py selftest           run the bundled tests against a local fixture site
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from seokit import (audit as auditmod, citations, compare as comparemod, content, crawl as crawlmod, gsc,  # noqa: E402
                    indexnow, llms, logs, presence, render, report, robots, schema, schemagen, speed)
from seokit.net import Fetcher, absolute, text_of  # noqa: E402
from seokit.page import Page  # noqa: E402


def _out_dir(args, url):
    host = urllib.parse.urlsplit(url if "://" in url else "https://" + url).netloc or "site"
    d = args.out or f"seo-report-{host}-{dt.date.today().isoformat()}"
    os.makedirs(d, exist_ok=True)
    return d


def _save(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(obj if isinstance(obj, str) else report.dumps(obj))
    return path


def _print_findings(res, limit=40):
    sc = res.get("scores")
    if sc:
        print(f"scores: SEO {sc.get('seo')} · AEO {sc.get('aeo')} · GEO {sc.get('geo')} · overall {sc.get('overall')}")
    for f in res.get("findings", [])[:limit]:
        print(f"[{f['severity']}] {f['id']}: {f['title']}")
        for e in f["evidence"][:3]:
            print(f"    - {e}")


def _load_json(path):
    if not path:
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def cmd_run(a):
    url = absolute(a.url)
    a.competitors = [absolute(c) for c in (a.competitors or [])]
    a.target = absolute(a.target) if a.target else None
    out = _out_dir(a, url)
    f = Fetcher(delay=a.delay, budget=a.budget)
    results, log = {}, []

    def step(name, fn):
        print(f"→ {name} …", flush=True)
        try:
            results[name] = fn()
            _save(os.path.join(out, f"{name}.json"), results[name])
            n = len(results[name].get("findings", [])) if isinstance(results[name], dict) else 0
            log.append(f"{name}: ok, {n} findings")
        except Exception as err:  # noqa: BLE001 - one tool failing must not stop the run
            results[name] = {"not_measured": f"{type(err).__name__}: {err}"[:300], "findings": []}
            log.append(f"{name}: FAILED {err}")
        print(f"  {log[-1]}", flush=True)

    facts = _load_json(a.facts) or {}
    brand = a.brand or facts.get("name")
    step("audit", lambda: auditmod.SiteAudit(url, max_pages=a.max_pages, fetcher=f, brand=brand).run())
    home = (results["audit"].get("facts") or {}).get("main_url") or url
    if not a.skip or "crawl" not in a.skip:
        step("crawl", lambda: crawlmod.Crawl(home, max_pages=a.crawl_pages, fetcher=f).run())
    if not a.skip or "render" not in a.skip:
        step("render", lambda: render.run(home, fetcher=f))
    if not a.skip or "speed" not in a.skip:
        pages = [p["final_url"] for p in results["audit"].get("pages", []) if p.get("status") == 200][:3] or [home]
        step("speed", lambda: speed.run(pages, fallback_render=not (a.skip and "render" in a.skip)))
    if not a.skip or "presence" not in a.skip:
        step("presence", lambda: presence.run(home, brand=brand))
    if a.competitors:
        step("content_gap", lambda: _content_gap(a.target or home, a.competitors, f))
    if a.gsc:
        step("gsc", lambda: {"tool": "gsc", **gsc.analyze(gsc.load(a.gsc), brand_terms=[brand] if brand else []),
                             "findings": []})
    if not a.skip or "llms" not in a.skip:
        try:
            draft = llms.build(home, facts=facts, max_pages=min(25, a.max_pages), fetcher=f)
            _save(os.path.join(out, "llms.txt.draft"), draft)
            log.append("llms: draft written (llms.txt.draft)")
        except Exception as err:  # noqa: BLE001
            log.append(f"llms: FAILED {err}")
    if facts.get("name") and facts.get("url"):
        _save(os.path.join(out, "schema-organization.jsonld"),
              json.dumps([schemagen.organization(facts), schemagen.website(facts)], ensure_ascii=False, indent=2))
        log.append("schema-gen: schema-organization.jsonld written from facts")
    combined, md, page = report.build(url, results)
    combined["run_log"], combined["created_at"] = log, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    combined["requests"] = f.count
    _save(os.path.join(out, "report.json"), combined)
    _save(os.path.join(out, "report.md"), md)
    _save(os.path.join(out, "report.html"), page)
    sc = combined["scores"]
    print(f"\nscores: SEO {sc['seo']} · AEO {sc['aeo']} · GEO {sc['geo']} · overall {sc['overall']}  "
          f"({len(combined['findings'])} findings, {f.count} requests)")
    print(f"report: {os.path.join(out, 'report.md')} · {os.path.join(out, 'report.html')} · {os.path.join(out, 'report.json')}")
    return 0


def _fetch_page(f, url):
    url = absolute(url)
    r = f.get(url)
    if r["status"] != 200:
        raise RuntimeError(f"{url} answered {r['status'] or r['error']}")
    return Page(r["final_url"], text_of(r), r["headers"])


def _content_gap(url, competitors, f):
    ours = _fetch_page(f, url)
    host = urllib.parse.urlsplit(ours.url).netloc
    res = {"tool": "content", "url": url, "analysis": content.analyze(ours, host=host),
           "components": content.components(ours), "competitors": [], "findings": []}
    comps = []
    for c in competitors:
        try:
            pg = _fetch_page(f, c)
            comp = content.components(pg)
            comps.append(comp)
            res["competitors"].append({"url": c, "components": comp,
                                       "score": content.analyze(pg, host=urllib.parse.urlsplit(pg.url).netloc)["score"]})
        except Exception as err:  # noqa: BLE001
            res["competitors"].append({"url": c, "not_measured": str(err)[:200]})
    res["gap"] = content.gap(res["components"], comps)
    from seokit.findings import Findings, scores
    F = Findings()
    if res["gap"]["missing"]:
        F.add("CONTENT-GAP", "medium", "content", "Competitor pages have things this page lacks",
              "Add what fits the buyer (real facts only); do not copy text.", res["gap"]["missing"])
    if res["analysis"]["score"] < 60:
        F.add("CONTENT-SCORE", "medium", "content", f"Content answerability {res['analysis']['score']}/100",
              "", res["analysis"]["suggestions"])
    res["findings"], res["scores"] = F.sorted(), scores(F.items)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("run", help="everything, one report")
    p.add_argument("url")
    p.add_argument("--brand")
    p.add_argument("--facts", help="facts.json confirmed by the owner (see templates/facts.json)")
    p.add_argument("--competitors", nargs="+", help="competitor URLs ranking for the target query")
    p.add_argument("--target", help="our page to compare with the competitors (default: home)")
    p.add_argument("--gsc", help="Search Console Queries.csv export")
    p.add_argument("--max-pages", type=int, default=20)
    p.add_argument("--crawl-pages", type=int, default=60)
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--budget", type=int, default=600, help="maximum requests to the site")
    p.add_argument("--skip", nargs="*", choices=["crawl", "render", "speed", "presence", "llms"])
    p.add_argument("--out")

    p = sub.add_parser("audit")
    p.add_argument("url")
    p.add_argument("--max-pages", type=int, default=20)
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--pages", nargs="+", help="re-check only these URLs")
    p.add_argument("--brand")
    p.add_argument("--no-live-bots", action="store_true")
    p.add_argument("--out")

    p = sub.add_parser("crawl")
    p.add_argument("url")
    p.add_argument("--max-pages", type=int, default=60)
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--out")

    p = sub.add_parser("render")
    p.add_argument("url")
    p.add_argument("--desktop", action="store_true")
    p.add_argument("--no-throttle", action="store_true")

    p = sub.add_parser("speed")
    p.add_argument("urls", nargs="+")
    p.add_argument("--desktop", action="store_true")

    p = sub.add_parser("content")
    p.add_argument("url")
    p.add_argument("--competitors", nargs="+", default=[])

    p = sub.add_parser("schema")
    p.add_argument("target", help="URL or a .json/.html file")

    p = sub.add_parser("schema-gen")
    p.add_argument("facts")
    p.add_argument("--html", action="store_true", help="print as <script> tags")

    p = sub.add_parser("robots")
    p.add_argument("url")
    p.add_argument("--test", nargs="*", default=[], help="paths or URLs to test")
    p.add_argument("--agent", default="googlebot")

    p = sub.add_parser("robots-gen")
    p.add_argument("--sitemap", nargs="+", default=[])
    p.add_argument("--no-ai-train", action="store_true")
    p.add_argument("--no-ai-search", action="store_true")
    p.add_argument("--disallow", nargs="*", default=[])

    p = sub.add_parser("llms")
    p.add_argument("url")
    p.add_argument("--facts")
    p.add_argument("--max-pages", type=int, default=30)

    p = sub.add_parser("presence")
    p.add_argument("url")
    p.add_argument("--brand")

    p = sub.add_parser("gsc")
    p.add_argument("csv")
    p.add_argument("--brand", nargs="*", default=[])
    p.add_argument("--min-impressions", type=int)

    p = sub.add_parser("citations")
    p.add_argument("action", choices=["template", "score"])
    p.add_argument("file", nargs="?", help="panel.csv to score")
    p.add_argument("--prompts", help="text file, one prompt per line")
    p.add_argument("--engines", nargs="*", default=citations.ENGINES)
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--out", default="ai-panel.csv")

    p = sub.add_parser("logs")
    p.add_argument("file")
    p.add_argument("--no-verify", action="store_true", help="skip downloading the official crawler IP ranges")

    p = sub.add_parser("indexnow")
    p.add_argument("--key", default=os.environ.get("INDEXNOW_KEY"))
    p.add_argument("--key-location")
    p.add_argument("--urls", required=True, help="file with one URL per line")
    p.add_argument("--cap", type=int, default=200)
    p.add_argument("--send", action="store_true", help="really send (default: dry run)")

    p = sub.add_parser("compare")
    p.add_argument("before")
    p.add_argument("after")

    sub.add_parser("selftest")

    a = ap.parse_args(argv)
    out = lambda obj: print(report.dumps(obj))  # noqa: E731

    for attr in ("url",):
        if getattr(a, attr, None):
            setattr(a, attr, absolute(getattr(a, attr)))
    if getattr(a, "pages", None):
        a.pages = [absolute(u) for u in a.pages]
    if getattr(a, "urls", None) and isinstance(a.urls, list):
        a.urls = [absolute(u) for u in a.urls]
    if getattr(a, "competitors", None) and a.cmd != "run":
        a.competitors = [absolute(u) for u in a.competitors]
    if a.cmd == "run":
        return cmd_run(a)
    if a.cmd == "audit":
        res = auditmod.SiteAudit(a.url, max_pages=a.max_pages, delay=a.delay, pages=a.pages, brand=a.brand,
                                 live_bot_test=not a.no_live_bots).run()
        d = _out_dir(a, a.url)
        _save(os.path.join(d, "audit.json"), res)
        _, md, page = report.build(a.url, {"audit": res})
        _save(os.path.join(d, "report.md"), md)
        _save(os.path.join(d, "report.html"), page)
        _print_findings(res)
        print(f"\nreport: {os.path.join(d, 'report.md')}")
    elif a.cmd == "crawl":
        res = crawlmod.Crawl(a.url, max_pages=a.max_pages, delay=a.delay).run()
        d = _out_dir(a, a.url)
        _save(os.path.join(d, "crawl.json"), res)
        print(f"{res['pages_crawled']} pages, {res['edges']} links, {res['requests']} requests")
        _print_findings(res)
    elif a.cmd == "render":
        res = render.run(a.url, mobile=not a.desktop, throttle=not a.no_throttle)
        out({k: v for k, v in res.items() if k != "findings"})
        _print_findings(res)
    elif a.cmd == "speed":
        out(speed.run(a.urls, strategy="desktop" if a.desktop else "mobile"))
    elif a.cmd == "content":
        res = _content_gap(a.url, a.competitors, Fetcher(delay=0.5))
        out({"url": res["url"], "score": res["analysis"]["score"], "signals": res["analysis"]["signals"],
             "suggestions": res["analysis"]["suggestions"], "components": res["components"], "gap": res["gap"],
             "competitors": [{"url": c["url"], "score": c.get("score"), "not_measured": c.get("not_measured")}
                             for c in res["competitors"]]})
    elif a.cmd == "schema":
        if not os.path.exists(a.target):
            a.target = absolute(a.target)
        if os.path.exists(a.target):
            with open(a.target, encoding="utf-8") as fh:
                raw = fh.read()
            pg = Page("file://" + a.target, raw if raw.lstrip().startswith("<") else
                      f'<script type="application/ld+json">{raw}</script>')
        else:
            pg = _fetch_page(Fetcher(delay=0), a.target)
        issues = schema.validate(pg.ld_items)
        out({"types": pg.ld_types, "parse_errors": pg.ld_errors, "rich_results_targeted": schema.rich_result_types(pg.ld_items),
             "errors": [i["message"] for i in issues if i["level"] == "error"],
             "warnings": [i["message"] for i in issues if i["level"] == "warning"],
             "next": "Confirm with https://search.google.com/test/rich-results"})
        return 1 if any(i["level"] == "error" for i in issues) or pg.ld_errors else 0
    elif a.cmd == "schema-gen":
        facts = _load_json(a.facts)
        objs = [schemagen.organization(facts), schemagen.website(facts)]
        print("\n".join(schemagen.script_tag(o) for o in objs) if a.html else json.dumps(objs, ensure_ascii=False, indent=2))
    elif a.cmd == "robots":
        base = a.url if "://" in a.url else "https://" + a.url
        parts = urllib.parse.urlsplit(base)
        r = Fetcher(delay=0).get(f"{parts.scheme}://{parts.netloc}/robots.txt")
        rb = robots.parse(text_of(r) if r["status"] == 200 else "")
        rows = [{"crawler": n, "purpose": p, "allows_home": robots.decide(rb, t, "/")[0],
                 "rule": robots.decide(rb, t, "/")[1]} for n, t, _, p in robots.CRAWLERS]
        tests = [{"path": t, "agent": a.agent, "allowed": robots.decide(rb, a.agent, t)[0],
                  "rule": robots.decide(rb, a.agent, t)[1]} for t in a.test]
        out({"status": r["status"], "sitemaps": rb["sitemaps"], "content_signal": rb["signals"], "crawlers": rows,
             "tests": tests})
    elif a.cmd == "robots-gen":
        print(robots.build({"ai_train": not a.no_ai_train, "ai_search": not a.no_ai_search}, a.sitemap,
                           disallow=a.disallow), end="")
    elif a.cmd == "llms":
        text = llms.build(a.url, facts=_load_json(a.facts), max_pages=a.max_pages)
        print(text, end="")
        problems = llms.check(text)
        if problems:
            print("# check: " + "; ".join(problems), file=sys.stderr)
    elif a.cmd == "presence":
        out(presence.run(a.url, brand=a.brand))
    elif a.cmd == "gsc":
        out(gsc.analyze(gsc.load(a.csv), brand_terms=a.brand, min_impr=a.min_impressions))
    elif a.cmd == "citations":
        if a.action == "template":
            if not a.prompts:
                ap.error("citations template needs --prompts FILE (one buyer prompt per line)")
            prompts = [x.strip() for x in open(a.prompts, encoding="utf-8") if x.strip()]
            citations.write_csv(citations.template(prompts, a.engines, a.runs), a.out)
            print(f"{a.out}: {len(prompts)} prompts × {len(a.engines)} engines × {a.runs} runs")
        else:
            if not a.file:
                ap.error("citations score needs the filled panel CSV")
            out(citations.score(a.file))
    elif a.cmd == "logs":
        ranges = {} if a.no_verify else logs.load_ranges()
        with open(a.file, encoding="utf-8", errors="replace") as fh:
            out(logs.analyze(fh, ranges))
    elif a.cmd == "indexnow":
        if not a.key:
            ap.error("--key (or INDEXNOW_KEY in the environment) is required")
        urls = [x.strip() for x in open(a.urls, encoding="utf-8") if x.strip().startswith("http")]
        res = indexnow.submit(urls, a.key, a.key_location, send=a.send, cap=a.cap)
        res.pop("key", None)
        out(res)
        return 1 if res.get("error") else 0
    elif a.cmd == "compare":
        c = comparemod.compare(_load_json(a.before), _load_json(a.after))
        print(comparemod.to_markdown(c))
    elif a.cmd == "selftest":
        import subprocess
        tests = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
        return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", tests, "-v"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
