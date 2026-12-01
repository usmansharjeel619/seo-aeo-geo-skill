"""Core Web Vitals: field data (CrUX, what Google ranks on) and lab data (PageSpeed Insights / Lighthouse).

Key: set GOOGLE_API_KEY (or PSI_API_KEY) in the environment to use the PageSpeed Insights and CrUX APIs; the owner
creates it (Google Cloud console → APIs & Services → Credentials, enable "PageSpeed Insights API" and "Chrome UX Report
API"). The skill never asks for the key in chat. Without a key, PageSpeed is tried keyless (often rate-limited) and the
Playwright lab run (`render`) is used as a fallback.

Thresholds (75th percentile): LCP ≤ 2.5 s good / > 4 s poor; INP ≤ 200 ms / > 500 ms; CLS ≤ 0.1 / > 0.25.
"""
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from .findings import Findings, scores
from .net import raw_fetch

PSI = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CRUX = "https://chromeuxreport.googleapis.com/v1/records:queryRecord"
GOOD = {"largest_contentful_paint": (2500, 4000), "interaction_to_next_paint": (200, 500),
        "cumulative_layout_shift": (0.1, 0.25), "first_contentful_paint": (1800, 3000),
        "experimental_time_to_first_byte": (800, 1800)}
LABEL = {"largest_contentful_paint": "LCP", "interaction_to_next_paint": "INP", "cumulative_layout_shift": "CLS",
         "first_contentful_paint": "FCP", "experimental_time_to_first_byte": "TTFB"}


def api_key():
    return os.environ.get("GOOGLE_API_KEY") or os.environ.get("PSI_API_KEY") or ""


def _get_json(url, data=None):
    if data is not None:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode())
            except Exception:  # noqa: BLE001
                return e.code, {}
        except Exception as e:  # noqa: BLE001
            return None, {"error": str(e)}
    r = raw_fetch(url, ua="seo-aeo-geo-skill", timeout=90)
    try:
        return r["status"], json.loads(r["body"].decode("utf-8", "replace"))
    except ValueError:
        return r["status"], {"error": r.get("error") or "not JSON"}


def rate(metric, value):
    good, poor = GOOD[metric]
    return "good" if value <= good else "poor" if value > poor else "needs improvement"


def crux(url=None, origin=None, form="PHONE"):
    key = api_key()
    if not key:
        return None, "no GOOGLE_API_KEY"
    body = {"formFactor": form}
    body["url" if url else "origin"] = url or origin
    status, data = _get_json(f"{CRUX}?key={urllib.parse.quote(key)}", body)
    if status == 404:
        return None, "not enough Chrome traffic for field data"
    if status != 200:
        return None, f"CrUX {status}: {str(data)[:200]}"
    out = {}
    for m, v in data.get("record", {}).get("metrics", {}).items():
        p75 = v.get("percentiles", {}).get("p75")
        if p75 is None or m not in GOOD:
            continue
        p75 = float(p75)
        out[LABEL[m]] = {"p75": p75, "rating": rate(m, p75)}
    return out, None


def psi(url, strategy="mobile"):
    key = api_key()
    q = {"url": url, "strategy": strategy}
    params = urllib.parse.urlencode(q) + "".join(f"&category={c}" for c in ("performance", "seo", "accessibility",
                                                                             "best-practices"))
    if key:
        params += "&key=" + urllib.parse.quote(key)
    status, data = _get_json(f"{PSI}?{params}")
    if status != 200:
        msg = data.get("error", {}).get("message", "") if isinstance(data.get("error"), dict) else data.get("error", "")
        return None, f"PageSpeed {status}: {str(msg)[:160]}"
    lh = data.get("lighthouseResult", {})
    cats = {k: round((v.get("score") or 0) * 100) for k, v in lh.get("categories", {}).items()}
    audits = lh.get("audits", {})
    lab = {k: audits.get(a, {}).get("displayValue") for k, a in (("LCP", "largest-contentful-paint"),
           ("CLS", "cumulative-layout-shift"), ("TBT", "total-blocking-time"), ("FCP", "first-contentful-paint"),
           ("SI", "speed-index"))}
    opps = []
    for a in audits.values():
        det = a.get("details", {})
        if det.get("type") == "opportunity" and (det.get("overallSavingsMs") or 0) >= 300:
            opps.append((det["overallSavingsMs"], f"{a.get('title')}: save ~{round(det['overallSavingsMs'] / 1000, 1)} s"))
    lcp_el = audits.get("largest-contentful-paint-element", {}).get("details", {})
    lcp_node = ""
    for item in lcp_el.get("items", []):
        for sub in item.get("items", []) if isinstance(item.get("items"), list) else [item]:
            node = sub.get("node") if isinstance(sub, dict) else None
            if node:
                lcp_node = node.get("snippet", "")[:160]
                break
    field = {}
    for m, v in data.get("loadingExperience", {}).get("metrics", {}).items():
        lm = m.lower().replace("_ms", "")
        if lm.endswith("_score"):  # PageSpeed reports CLS as CUMULATIVE_LAYOUT_SHIFT_SCORE (×100)
            lm = lm[: -len("_score")]
        if lm in GOOD and "percentile" in v:
            val = v["percentile"] / (100 if lm == "cumulative_layout_shift" else 1)
            field[LABEL[lm]] = {"p75": val, "rating": rate(lm, val)}
    return {"categories": cats, "lab": lab, "lcp_element": lcp_node, "field": field,
            "opportunities": [t for _, t in sorted(opps, reverse=True)[:6]]}, None


def run(urls, strategy="mobile", fallback_render=True):
    F, results = Findings(), []
    origin = None
    for url in urls:
        rec = {"url": url}
        p, err = psi(url, strategy)
        rec["psi"] = p if p else {"not_measured": err}
        c, cerr = crux(url=url, form="PHONE" if strategy == "mobile" else "DESKTOP")
        rec["crux_url"] = c if c else {"not_measured": cerr}
        if origin is None:
            parts = urllib.parse.urlsplit(url)
            origin = f"{parts.scheme}://{parts.netloc}"
        if not p and fallback_render:
            from . import render
            if render.available():
                try:
                    _, lab, _ = render.render(url)
                    rec["playwright_lab"] = lab
                except Exception as e:  # noqa: BLE001
                    rec["playwright_lab"] = {"not_measured": str(e)[:200]}
        results.append(rec)
    oc, oerr = crux(origin=origin, form="PHONE" if strategy == "mobile" else "DESKTOP") if origin else (None, "no url")
    field_sources = [(r["url"], r["crux_url"]) for r in results if "not_measured" not in r["crux_url"]]
    field_sources += [(r["url"], r["psi"]["field"]) for r in results if r["psi"].get("field")]
    if oc:
        field_sources.append((origin + " (whole site)", oc))
    for src, metrics in field_sources:
        for m, v in metrics.items():
            if m in ("LCP", "INP", "CLS") and v["rating"] != "good":
                sev = "high" if v["rating"] == "poor" else "medium"
                unit = "" if m == "CLS" else " ms"
                F.add(f"CWV-{m}-{v['rating'].upper().replace(' ', '-')}", sev, "speed",
                      f"Field {m} is {v['rating']}: p75 {v['p75']}{unit} ({src})",
                      "Field data from real Chrome users over 28 days: this is what Google's page experience uses.",
                      who="developer")
    for r in results:
        if r["psi"].get("opportunities"):
            F.add("PSI-OPPORTUNITIES", "info", "speed", f"Lighthouse opportunities for {r['url']}", "",
                  r["psi"]["opportunities"], who="developer")
        lab = r.get("playwright_lab") or {}
        if lab.get("lcp") and lab["lcp"] > 2.5:
            F.add("LAB-LCP-POOR" if lab["lcp"] > 4 else "LAB-LCP-SLOW", "medium" if lab["lcp"] > 4 else "low", "speed",
                  f"Lab LCP {lab['lcp']} s on a throttled phone ({r['url']})",
                  f"LCP element: {lab.get('lcp_element')}. Lab only (good ≤ 2.5 s); confirm with field data.",
                  who="developer")
        if lab.get("cls", 0) > 0.1:
            F.add("LAB-CLS", "low", "speed", f"Lab CLS {lab['cls']} ({r['url']})",
                  "Good ≤ 0.1: give images and embeds width/height, reserve space for late content.", who="developer")
        if lab.get("long_tasks_ms", 0) > 600:
            F.add("LAB-LONG-TASKS", "low", "speed", f"{lab['long_tasks_ms']} ms main-thread blocking ({r['url']})",
                  "Heavy JavaScript hurts INP (good ≤ 200 ms).", who="developer")
    measured = bool(field_sources) or any("categories" in r["psi"] for r in results) or any(
        "lcp" in (r.get("playwright_lab") or {}) for r in results)
    return {"tool": "speed", "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "strategy": strategy, "api_key_used": bool(api_key()), "origin_field": oc or {"not_measured": oerr},
            "pages": results, "measured": measured, "findings": F.sorted(), "scores": scores(F.items)}
