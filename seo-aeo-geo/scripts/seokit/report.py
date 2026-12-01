"""Merge the outputs of every tool into one report: scores, a ranked action plan, and the evidence.

Writes report.md (people), report.html (a self-contained page to share) and plan.json (agents).
"""
import html
import json

from .findings import SEVERITY_ORDER, scores

WHO = {"agent": "Agent (can do it now)", "developer": "Developer / code change", "owner": "Owner decision or account"}
EFFORT_RANK = {"S": 0, "M": 1, "L": 2}
MANUAL = [
    ("Search Console → Settings → Search generative AI control", "Must be 'included', or the site is excluded from AI "
     "Overviews and AI Mode."),
    ("Search Console → Performance (28 days) and Generative AI performance report", "Baseline clicks, impressions, "
     "CTR, position; AI-feature impressions. Export Queries.csv / Pages.csv for `seo.py gsc`."),
    ("Search Console → Pages (indexing) and Sitemaps", "Indexed vs not indexed with reasons; sitemap discovered count."),
    ("Search Console → URL Inspection on home + 2 key pages", "'URL is on Google'; Google-selected canonical = yours."),
    ("Bing Webmaster Tools → AI Performance, Sitemaps, Recommendations", "Copilot citations and grounding queries."),
    ("Rich Results Test on 1 page per template", "Confirms what `schema` flags; no API exists."),
    ("Google Business Profile (local businesses)", "One verified listing; same name, address, phone as the site."),
    ("AI answer panel (`seo.py citations template`)", "10-20 buyer prompts × engines × 3 runs, logged out; record "
     "mention and citation rates monthly."),
    ("GA4: AI Assistant channel + a custom rule for perplexity.ai and claude.ai", "Measure visits from AI answers; "
     "ChatGPT links carry utm_source=chatgpt.com."),
]


# the same problem found by two tools is one finding (scored once, evidence combined)
SAME_AS = {"CRAWL-BROKEN-LINKS": "BROKEN-LINKS", "CRAWL-LINKS-TO-REDIRECTS": "LINKS-TO-REDIRECTS",
           "RENDER-TEXT-JS-ONLY": "JS-ONLY-CONTENT", "AI-BOTS-SEE-NO-TEXT": "JS-ONLY-CONTENT"}


def merge(results):
    """results: dict tool -> output. Returns combined findings: one per problem, highest severity kept, evidence
    from every tool and page merged."""
    best = {}
    for tool, res in results.items():
        for f in (res or {}).get("findings", []):
            key = SAME_AS.get(f["id"], f["id"])
            cur = best.get(key)
            if not cur:
                best[key] = dict(f, id=key, tool=tool, evidence=list(f.get("evidence", [])),
                                 evidence_total=f.get("evidence_total", len(f.get("evidence", []))))
                continue
            extra = list(f.get("evidence", []))
            if f["title"] != cur["title"] and not extra:
                extra = [f["title"]]
            new = [e for e in extra if e not in cur["evidence"]]
            cur["evidence"] = (cur["evidence"] + new)[:25]
            cur["evidence_total"] = cur.get("evidence_total", 0) + len(new)
            if tool not in cur["tool"].split("+"):
                cur["tool"] = cur["tool"] + "+" + tool
            if SEVERITY_ORDER[f["severity"]] < SEVERITY_ORDER[cur["severity"]]:
                cur.update(severity=f["severity"], title=f["title"], detail=f["detail"])
    items = sorted(best.values(), key=lambda f: (SEVERITY_ORDER[f["severity"]], EFFORT_RANK.get(f.get("effort", "M"), 1),
                                                 f["area"], f["id"]))
    return items


def plan(items):
    """Order of work: severity first, quick wins before big jobs, owner decisions surfaced at once."""
    steps = []
    for i, f in enumerate([f for f in items if f["severity"] != "info"], 1):
        steps.append({"step": i, "id": f["id"], "severity": f["severity"], "who": f.get("who", "agent"),
                      "effort": f.get("effort", "S"), "title": f["title"], "how": f.get("fix", ""), "tool": f["tool"]})
    return steps


def to_markdown(site, results, items, sc):
    a = results.get("audit") or {}
    facts = a.get("facts", {})
    lines = [f"# SEO · AEO · GEO report: {site}", "",
             f"Scores: **SEO {sc['seo']}** · **AEO {sc['aeo']}** · **GEO {sc['geo']}** · overall **{sc['overall']}**/100 "
             "(100 minus weighted findings; a guide, not Google's view).", ""]
    counts = {s: sum(1 for f in items if f["severity"] == s) for s in SEVERITY_ORDER}
    lines.append("Findings: " + " · ".join(f"{n} {s}" for s, n in counts.items() if n))
    lines += ["", "## Key facts", ""]
    for k in ("main_url", "platform", "cdn", "sitemap_urls", "unknown_url_status", "llms_txt", "languages_seen",
              "content_score_avg", "organization_names", "trust_pages"):
        if k in facts:
            lines.append(f"- **{k.replace('_', ' ')}**: {facts[k]}")
    pres = results.get("presence") or {}
    if pres.get("common_crawl"):
        lines.append(f"- **Common Crawl**: {pres['common_crawl']}")
    if pres.get("wayback"):
        lines.append(f"- **Wayback**: {pres['wayback']}")
    sp = results.get("speed") or {}
    for pg in sp.get("pages", []):
        field = pg.get("crux_url") if "not_measured" not in pg.get("crux_url", {}) else (pg.get("psi") or {}).get("field")
        lab = pg.get("playwright_lab") or (pg.get("psi") or {}).get("lab")
        lines.append(f"- **Speed {pg['url']}**: field {field or 'not measured'}; lab {lab or 'not measured'}")
    rd = results.get("render") or {}
    if rd.get("measured"):
        lines.append(f"- **Raw HTML holds {rd.get('text_in_raw_html_pct')} % of the rendered text** (home page)")
    crawlers = facts.get("crawlers") or []
    if crawlers:
        lines += ["", "## Crawler access", "", "| Crawler | Purpose | robots.txt allows / | Live test |", "|---|---|---|---|"]
        for c in crawlers:
            live = c.get("live_status", "token only")
            if c.get("challenged"):
                live = f"{live} (challenge page)"
            lines.append(f"| {c['crawler']} | {c['purpose']} | {'yes' if c['robots_allows_home'] else '**no** ' + (c.get('rule') or '')} | {live} |")
    lines += ["", "## Action plan (in this order)", "", "| # | Severity | Who | Effort | What | How to fix |",
              "|---|---|---|---|---|---|"]
    for s in plan(items):
        lines.append(f"| {s['step']} | {s['severity']} | {s['who']} | {s['effort']} | {s['title']} `{s['id']}` | `{s['how']}` |")
    lines += ["", "## Findings with evidence", ""]
    for f in items:
        lines.append(f"### [{f['severity'].upper()}] {f['title']} `{f['id']}`")
        if f["detail"]:
            lines.append(f["detail"])
        for e in f["evidence"]:
            lines.append(f"- {e}")
        if f.get("evidence_total", 0) > len(f["evidence"]):
            lines.append(f"- … {f['evidence_total'] - len(f['evidence'])} more (see JSON)")
        lines.append(f"\nWho: {WHO.get(f.get('who'), f.get('who'))} · Effort: {f.get('effort')} · Pillars: "
                     f"{', '.join(f['pillars']).upper()} · Fix guide: `{f.get('fix')}` · Tool: {f['tool']}\n")
    not_measured = [f"{t}: {r.get('not_measured')}" for t, r in results.items() if r and r.get("not_measured")]
    for pg in sp.get("pages", []):
        for k in ("psi", "crux_url"):
            if "not_measured" in (pg.get(k) or {}):
                not_measured.append(f"speed {k} {pg['url']}: {pg[k]['not_measured']}")
    if not_measured:
        lines += ["## Not measured (no fake passes)", ""] + [f"- {x}" for x in not_measured] + [""]
    lines += ["## Checks that need the owner's dashboards", ""] + [f"- **{a}**: {b}" for a, b in MANUAL]
    return "\n".join(lines) + "\n"


def to_html(site, md_text, sc, items):
    """A small self-contained HTML page: score cards, plan table and findings (rendered from the same data)."""
    esc = html.escape
    sev_color = {"critical": "#b42318", "high": "#c4320a", "medium": "#b54708", "low": "#475467", "info": "#667085"}
    cards = "".join(f'<div class="card"><div class="n">{sc[k]}</div><div class="l">{k.upper()}</div></div>'
                    for k in ("overall", "seo", "aeo", "geo"))
    rows = "".join(
        f'<tr><td>{s["step"]}</td><td><span class="sev" style="background:{sev_color[s["severity"]]}">{s["severity"]}</span></td>'
        f'<td>{esc(s["who"])}</td><td>{s["effort"]}</td><td>{esc(s["title"])} <code>{s["id"]}</code></td></tr>'
        for s in plan(items))
    det = "".join(
        f'<details><summary><span class="sev" style="background:{sev_color[f["severity"]]}">{f["severity"]}</span> '
        f'{esc(f["title"])} <code>{f["id"]}</code></summary><p>{esc(f["detail"])}</p><ul>'
        + "".join(f"<li>{esc(str(e))}</li>" for e in f["evidence"]) + f'</ul><p class="m">Fix guide: {esc(f.get("fix", ""))} · '
        f'who: {esc(f.get("who", ""))} · pillars: {", ".join(f["pillars"]).upper()}</p></details>' for f in items)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SEO · AEO · GEO report: {esc(site)}</title><style>
body{{font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#101828;background:#f9fafb}}
main{{max-width:1100px;margin:0 auto;padding:24px}} h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#475467;margin:0 0 20px}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px}}
.card{{background:#fff;border:1px solid #eaecf0;border-radius:10px;padding:14px;text-align:center}}
.card .n{{font-size:30px;font-weight:700}} .card .l{{color:#475467;font-size:12px;letter-spacing:.06em}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #eaecf0;border-radius:10px;overflow:hidden}}
td,th{{padding:8px 10px;border-bottom:1px solid #eaecf0;text-align:left;vertical-align:top}} th{{background:#f2f4f7;font-size:13px}}
.sev{{color:#fff;border-radius:4px;padding:1px 6px;font-size:12px}} code{{font-size:12px;color:#475467}}
details{{background:#fff;border:1px solid #eaecf0;border-radius:8px;margin:8px 0;padding:8px 12px}} summary{{cursor:pointer}}
.m{{color:#667085;font-size:13px}} h2{{font-size:18px;margin:28px 0 10px}}
@media (max-width:640px){{.cards{{grid-template-columns:repeat(2,1fr)}}}}
@media (prefers-color-scheme:dark){{body{{background:#0c111d;color:#f2f4f7}} .card,table,details{{background:#161b26;border-color:#333741}} th{{background:#1f242f}} td,th{{border-color:#333741}} .sub,.m,.card .l,code{{color:#94969c}}}}
</style></head><body><main><h1>SEO · AEO · GEO report</h1><p class="sub">{esc(site)} · scores are 100 minus weighted findings</p>
<div class="cards">{cards}</div><h2>Action plan</h2><table><tr><th>#</th><th>Severity</th><th>Who</th><th>Effort</th><th>What</th></tr>{rows}</table>
<h2>Findings and evidence</h2>{det}<h2>Full text report</h2><details><summary>report.md</summary><pre style="white-space:pre-wrap">{esc(md_text)}</pre></details>
</main></body></html>"""


def build(site, results):
    items = merge(results)
    sc = scores(items)
    md = to_markdown(site, results, items, sc)
    return {"site": site, "scores": sc, "findings": items, "plan": plan(items)}, md, to_html(site, md, sc, items)


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)
