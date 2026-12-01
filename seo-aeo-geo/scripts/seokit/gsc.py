"""Search Console opportunities from an exported CSV (no API key, no sign-in by the agent).

Owner (or agent in the owner's signed-in browser): Search Console → Performance → last 3 months → Export → CSV.
Use Queries.csv and Pages.csv from the zip, or any CSV with columns query, page, clicks, impressions, ctr, position
(e.g. from the Search Console API or Looker Studio) to also find cannibalisation.
"""
import csv
import io
import re

# Rough organic CTR by position (industry averages vary a lot; used only to spot outliers).
CTR_CURVE = {1: 0.27, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.055, 6: 0.045, 7: 0.035, 8: 0.03, 9: 0.025, 10: 0.02}
QUESTION = re.compile(r"^(what|how|why|when|where|which|who|can|does|do|is|are|should|will|best|vs|cost|price|"
                      r"ما|كيف|لماذا|متى|أين|هل|كم|افضل|أفضل|سعر)\b|\?|؟|\bvs\.?\b|\bversus\b", re.I)
ALIASES = {"query": ("query", "top queries", "queries", "الاستعلامات", "أهم طلبات البحث", "search query"),
           "page": ("page", "top pages", "pages", "landing page", "url", "الصفحات", "أهم الصفحات"),
           "clicks": ("clicks", "النقرات"), "impressions": ("impressions", "مرات الظهور"),
           "ctr": ("ctr", "نسبة النقر إلى الظهور"), "position": ("position", "average position", "الموضع", "متوسط الموضع")}


def _num(v):
    v = str(v or "").strip().replace("%", "").replace("\u00a0", "").strip()
    if re.fullmatch(r"\d+,\d{1,2}", v):  # decimal comma (8,4 / 0,25) from a localised export
        v = v.replace(",", ".")
    v = v.replace(",", "")
    try:
        return float(v)
    except ValueError:
        return 0.0


def load(path_or_text):
    text = path_or_text
    if "\n" not in path_or_text and len(path_or_text) < 500:
        with open(path_or_text, encoding="utf-8-sig") as fh:
            text = fh.read()
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    head = [h.strip().lower() for h in rows[0]]
    idx = {}
    for key, names in ALIASES.items():
        for i, h in enumerate(head):
            if h in names or any(h.startswith(n) for n in names):
                idx.setdefault(key, i)
    out = []
    for r in rows[1:]:
        if not r:
            continue
        rec = {k: (r[i] if i < len(r) else "") for k, i in idx.items()}
        for k in ("clicks", "impressions", "position"):
            rec[k] = _num(rec.get(k))
        ctr = rec.get("ctr", "")
        rec["ctr"] = _num(ctr) / (100 if "%" in str(ctr) or _num(ctr) > 1 else 1) if ctr != "" else (
            rec["clicks"] / rec["impressions"] if rec["impressions"] else 0)
        out.append(rec)
    return out


def analyze(rows, brand_terms=(), min_impr=None):
    if not rows:
        return {"error": "no rows"}
    if "query" not in rows[0] and "page" not in rows[0]:
        return {"error": "this CSV has neither a query nor a page column; use Queries.csv or Pages.csv from the "
                         "Search Console export (Dates.csv / Countries.csv cannot be analysed for opportunities)"}
    total_impr = sum(r["impressions"] for r in rows)
    min_impr = min_impr or max(10, int(total_impr * 0.001))
    key = "query" if "query" in rows[0] else "page"
    brand_rx = re.compile("|".join(re.escape(b.lower()) for b in brand_terms if b), re.I) if any(brand_terms) else None
    out = {"rows": len(rows), "dimension": key, "totals": {"clicks": sum(r["clicks"] for r in rows),
           "impressions": total_impr}, "min_impressions_used": min_impr}
    striking = [r for r in rows if 4 <= r["position"] <= 20 and r["impressions"] >= min_impr]
    out["striking_distance"] = [{key: r[key], "position": round(r["position"], 1), "impressions": int(r["impressions"]),
                                 "clicks": int(r["clicks"]), **({"page": r["page"]} if "page" in r and key != "page" else {})}
                                for r in sorted(striking, key=lambda r: -r["impressions"])[:30]]
    gaps = []
    for r in rows:
        pos = int(round(r["position"]))
        exp = CTR_CURVE.get(pos)
        if exp and r["impressions"] >= min_impr * 2 and r["ctr"] < 0.5 * exp:
            gaps.append({key: r[key], "position": round(r["position"], 1), "ctr_pct": round(100 * r["ctr"], 2),
                         "typical_ctr_pct": round(100 * exp, 1), "impressions": int(r["impressions"])})
    out["ctr_gaps"] = sorted(gaps, key=lambda g: -g["impressions"])[:20]
    if key == "query":
        qs = [r for r in rows if QUESTION.search(r["query"]) and r["impressions"] >= max(3, min_impr // 3)]
        out["question_queries"] = [{"query": r["query"], "impressions": int(r["impressions"]),
                                    "position": round(r["position"], 1)} for r in sorted(qs, key=lambda r: -r["impressions"])[:30]]
        if brand_rx:
            b = [r for r in rows if brand_rx.search(r["query"])]
            out["brand_share_of_clicks_pct"] = round(100 * sum(r["clicks"] for r in b) / max(1, out["totals"]["clicks"]), 1)
    if "query" in rows[0] and "page" in rows[0]:
        by_q = {}
        for r in rows:
            if r["impressions"] >= min_impr:
                by_q.setdefault(r["query"], []).append(r)
        cann = []
        for q, rs in by_q.items():
            pages = {r["page"] for r in rs}
            if len(pages) >= 2:
                cann.append({"query": q, "pages": sorted(pages)[:5], "impressions": int(sum(r["impressions"] for r in rs))})
        out["cannibalisation"] = sorted(cann, key=lambda c: -c["impressions"])[:20]
    if key == "page":
        out["pages_without_clicks"] = [{"page": r["page"], "impressions": int(r["impressions"]),
                                        "position": round(r["position"], 1)}
                                       for r in sorted(rows, key=lambda r: -r["impressions"])
                                       if r["clicks"] == 0 and r["impressions"] >= min_impr][:20]
    return out
