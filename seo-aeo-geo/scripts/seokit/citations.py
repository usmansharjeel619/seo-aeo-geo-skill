"""AI visibility panel: a fixed set of buyer prompts, asked several times in each AI engine, scored as mention and
citation RATES (AI answers change from run to run, so one check proves nothing).

1. `seo.py citations template --brand ... --prompts prompts.txt` writes panel.csv (prompt × engine × run).
2. Someone (or the agent in a clean, logged-out browser) fills mentioned / cited_url / wrong_facts per row.
3. `seo.py citations score panel.csv` gives rates with 95 % confidence intervals. Repeat monthly with the same prompts.
"""
import csv
import math

ENGINES = ["ChatGPT", "Perplexity", "Google AI Mode", "Gemini", "Copilot", "Claude"]
FIELDS = ["prompt", "engine", "run", "date", "mentioned (y/n)", "cited_our_url (y/n)", "position_in_list", "cited_urls",
          "wrong_facts", "notes"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(100 * (c - m) / d, 1), round(100 * (c + m) / d, 1))


def template(prompts, engines=ENGINES, runs=3):
    rows = []
    for p in prompts:
        for e in engines:
            for i in range(1, runs + 1):
                rows.append({"prompt": p, "engine": e, "run": i})
    return rows


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def score(path):
    with open(path, encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if (r.get("mentioned (y/n)") or "").strip()]
    yes = lambda v: (v or "").strip().lower() in ("y", "yes", "1", "true", "نعم")  # noqa: E731
    out = {"answered_rows": len(rows), "by_engine": {}, "by_prompt": {}, "wrong_facts": []}
    for key, bucket in (("engine", "by_engine"), ("prompt", "by_prompt")):
        groups = {}
        for r in rows:
            groups.setdefault(r[key], []).append(r)
        for g, rs in groups.items():
            n = len(rs)
            m = sum(yes(r["mentioned (y/n)"]) for r in rs)
            c = sum(yes(r["cited_our_url (y/n)"]) for r in rs)
            out[bucket][g] = {"runs": n, "mention_rate_pct": round(100 * m / n, 1), "mention_ci95": wilson(m, n),
                              "citation_rate_pct": round(100 * c / n, 1), "citation_ci95": wilson(c, n)}
    n = len(rows)
    m = sum(yes(r["mentioned (y/n)"]) for r in rows)
    c = sum(yes(r["cited_our_url (y/n)"]) for r in rows)
    out["overall"] = {"runs": n, "mention_rate_pct": round(100 * m / n, 1) if n else 0, "mention_ci95": wilson(m, n),
                      "citation_rate_pct": round(100 * c / n, 1) if n else 0, "citation_ci95": wilson(c, n)}
    out["wrong_facts"] = sorted({f"{r['engine']}: {r['wrong_facts']}" for r in rows if (r.get("wrong_facts") or "").strip()})
    comp = {}
    for r in rows:
        for u in (r.get("cited_urls") or "").replace(",", " ").split():
            host = u.split("/")[2] if "://" in u else u
            comp[host] = comp.get(host, 0) + 1
    out["most_cited_domains"] = sorted(comp.items(), key=lambda kv: -kv[1])[:15]
    return out
