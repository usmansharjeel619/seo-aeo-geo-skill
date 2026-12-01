"""Raw HTML vs rendered page (what AI crawlers see vs what Google and visitors see), plus phone lab metrics.

Needs Playwright (optional):  pip install playwright && python -m playwright install chromium
Without it the tool reports "not measured" instead of guessing.
"""
import datetime as dt

from .findings import Findings, scores
from .net import BROWSER_UA, MOBILE_UA, Fetcher, text_of
from .page import Page

LAB_JS = """
() => new Promise(resolve => {
  const out = {lcp: null, lcp_element: null, cls: 0, long_tasks_ms: 0};
  try {
    new PerformanceObserver(l => { for (const e of l.getEntries()) { out.lcp = e.startTime;
      const el = e.element; out.lcp_element = el ? (el.tagName + (el.id ? '#' + el.id : '') +
        (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '') +
        (el.currentSrc ? ' ' + el.currentSrc.slice(0, 120) : '')) : null; } })
      .observe({type: 'largest-contentful-paint', buffered: true});
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) out.cls += e.value; })
      .observe({type: 'layout-shift', buffered: true});
    new PerformanceObserver(l => { for (const e of l.getEntries()) out.long_tasks_ms += Math.max(0, e.duration - 50); })
      .observe({type: 'longtask', buffered: true});
  } catch (e) { out.error = String(e); }
  const nav = performance.getEntriesByType('navigation')[0];
  setTimeout(() => { out.ttfb = nav ? nav.responseStart : null; out.fcp = (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime || null;
    out.transfer_kb = Math.round(performance.getEntriesByType('resource').reduce((s, r) => s + (r.transferSize || 0), nav ? nav.transferSize : 0) / 1024);
    out.requests = performance.getEntriesByType('resource').length + 1; resolve(out); }, 2500);
})
"""


def available():
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _summary(pg):
    return {"title": pg.title, "description": pg.description, "canonical": pg.canonicals[:1], "robots": pg.robots_meta,
            "h1": pg.h1[:3], "words": pg.words, "links": len(pg.anchors), "jsonld_types": pg.ld_types,
            "hreflang": len(pg.hreflang)}


def render(url, mobile=True, throttle=True, timeout_ms=45000):
    """Return (rendered_html, lab_metrics, console_errors) or raise RuntimeError if Playwright is missing."""
    if not available():
        raise RuntimeError("Playwright is not installed: pip install playwright && python -m playwright install chromium")
    from playwright.sync_api import sync_playwright
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(user_agent=MOBILE_UA if mobile else BROWSER_UA,
                                  viewport={"width": 412, "height": 823} if mobile else {"width": 1350, "height": 940},
                                  device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(m.text[:200]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        if throttle:
            cdp = ctx.new_cdp_session(page)
            # Lighthouse "slow 4G" style: 150 ms RTT, 1.6 Mbps down, 750 kbps up, 4x CPU slowdown
            cdp.send("Network.enable")
            cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                     "downloadThroughput": 1.6 * 1024 * 1024 / 8, "uploadThroughput": 750 * 1024 / 8})
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        page.goto(url, wait_until="load", timeout=timeout_ms)
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:  # noqa: BLE001 - pages with polling never go idle
            pass
        lab = page.evaluate(LAB_JS)
        html = page.content()
        browser.close()
    for k in ("lcp", "fcp", "ttfb"):
        if lab.get(k) is not None:
            lab[k] = round(lab[k] / 1000, 2)
    lab["cls"] = round(lab.get("cls") or 0, 3)
    lab["long_tasks_ms"] = round(lab.get("long_tasks_ms") or 0)
    return html, lab, errors


def run(url, fetcher=None, mobile=True, throttle=True):
    F = Findings()
    f = fetcher or Fetcher(delay=0.5)
    raw_res = f.get(url)
    raw = Page(raw_res["final_url"], text_of(raw_res), raw_res["headers"])
    out = {"tool": "render", "url": url, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "raw": _summary(raw), "rendered": None, "lab": None, "measured": False}
    try:
        html, lab, errors = render(raw_res["final_url"], mobile=mobile, throttle=throttle)
    except Exception as err:  # noqa: BLE001
        out["not_measured"] = str(err)[:300]
        out["findings"], out["scores"] = [], {}
        return out
    ren = Page(raw_res["final_url"], html)
    out.update({"rendered": _summary(ren), "lab": lab, "console_errors": errors[:10], "measured": True})
    rw, nw = raw.words, ren.words
    out["text_in_raw_html_pct"] = round(100 * rw / nw) if nw else 100
    if nw >= 150 and rw < 0.5 * nw:
        F.add("RENDER-TEXT-JS-ONLY", "critical" if rw < 80 else "high", "technical",
              f"Only {out['text_in_raw_html_pct']} % of the page text is in the raw HTML",
              f"Raw HTML: {rw} words; after JavaScript: {nw}. AI crawlers (GPTBot, ClaudeBot, PerplexityBot, "
              "OAI-SearchBot) do not run JavaScript. Server-render or pre-render this content.", who="developer", effort="L")
    for key, label in (("title", "title"), ("description", "meta description"), ("canonical", "canonical"),
                       ("robots", "meta robots")):
        a, b = _summary(raw)[key], _summary(ren)[key]
        if a != b:
            sev = "high" if key in ("canonical", "robots") else "medium"
            F.add(f"RENDER-{key.upper()}-CHANGED", sev, "technical", f"JavaScript changes the {label}",
                  f"Raw: {a!r} → rendered: {b!r}. Crawlers that do not render see the raw value; put the final value "
                  "in the server HTML.", who="developer")
    only_js_types = sorted(set(ren.ld_types) - set(raw.ld_types))
    if only_js_types:
        F.add("RENDER-SCHEMA-JS-ONLY", "medium", "schema", "Structured data added only by JavaScript",
              "Google can read it after rendering, but other engines and AI crawlers will not.", only_js_types,
              who="developer")
    if len(ren.anchors) > 1.5 * len(raw.anchors) + 5:
        F.add("RENDER-LINKS-JS-ONLY", "medium", "links", "Most links appear only after JavaScript",
              f"Raw HTML: {len(raw.anchors)} links; rendered: {len(ren.anchors)}. Use real <a href> in the server HTML.",
              who="developer")
    if lab.get("lcp") and lab["lcp"] > 4.0:
        F.add("LAB-LCP-POOR", "high", "speed", f"Phone lab LCP {lab['lcp']} s (poor > 4 s)",
              f"Largest element: {lab.get('lcp_element')}. Lab value on a throttled phone; field data (CrUX) decides "
              "ranking.", who="developer")
    elif lab.get("lcp") and lab["lcp"] > 2.5:
        F.add("LAB-LCP-SLOW", "medium", "speed", f"Phone lab LCP {lab['lcp']} s (good ≤ 2.5 s)",
              f"Largest element: {lab.get('lcp_element')}.", who="developer")
    if lab.get("cls", 0) > 0.1:
        F.add("LAB-CLS", "medium" if lab["cls"] <= 0.25 else "high", "speed", f"Layout shift CLS {lab['cls']} (good ≤ 0.1)",
              "Give images/embeds width and height; reserve space for banners and fonts.", who="developer")
    if lab.get("long_tasks_ms", 0) > 600:
        F.add("LAB-LONG-TASKS", "medium", "speed", f"{lab['long_tasks_ms']} ms of main-thread blocking (TBT-like)",
              "Heavy JavaScript hurts INP (good ≤ 200 ms). Defer or remove unneeded scripts.", who="developer")
    if errors:
        F.add("RENDER-CONSOLE-ERRORS", "low", "technical", "JavaScript errors while loading", "", errors[:10],
              who="developer")
    out["findings"], out["scores"] = F.sorted(), scores(F.items)
    return out
