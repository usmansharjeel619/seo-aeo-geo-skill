# Tools manual (`scripts/seo.py`)

Python 3.9+, standard library only. **Optional:** Playwright, for `render` and the speed fallback:

```bash
pip install playwright && python -m playwright install chromium
```

Every tool:

- is polite: it uses a delay between requests and a request budget, and the crawl obeys robots.txt;
- never raises on network errors;
- reports anything it could not check as **not measured**.

`seo.py selftest` runs the full test suite against two local fixture sites (one broken, one clean) with no internet.

| Command | Key options | Output | If it cannot measure |
|---|---|---|---|
| `run URL` | `--brand`, `--facts facts.json`, `--competitors URL…`, `--target URL`, `--gsc Queries.csv`, `--max-pages 20`, `--crawl-pages 60`, `--delay 1`, `--budget 600`, `--skip crawl render speed presence llms`, `--out DIR` | `DIR/report.md`, `report.html`, `report.json` (scores, findings, plan, run log), one JSON per tool, `llms.txt.draft`, `schema-organization.jsonld` | a failing tool is logged in `run_log`; the rest continue |
| `audit URL` | `--max-pages`, `--pages URL…` (re-check only these), `--brand`, `--no-live-bots` | `audit.json`, `report.md`, `report.html` | — |
| `crawl URL` | `--max-pages 60` | `crawl.json`: pages with depth, findings, weakest-linked sitemap pages | raise `--max-pages` if orphans are "unsure" |
| `render URL` | `--desktop`, `--no-throttle` | raw vs rendered summary, % of text in raw HTML, lab LCP / CLS / long tasks, console errors | without Playwright: "not measured", then use `curl` for the raw HTML and PageSpeed in a browser |
| `speed URL…` | `--desktop`; env `GOOGLE_API_KEY` | PSI categories, lab metrics, LCP element, opportunities, CrUX field p75 for the URL and origin | without a key PSI is often rate-limited (429): the Playwright lab is used; otherwise open pagespeed.web.dev by hand |
| `content URL` | `--competitors URL…` | score 0-100, signals, suggestions, components, gap vs competitors | — |
| `schema URL\|FILE` | | types, parse errors, required (errors) and recommended (warnings) properties; exit code 1 on errors | confirm in the Rich Results Test (no API exists) |
| `schema-gen facts.json` | `--html` | Organization / LocalBusiness + WebSite JSON-LD with one `@id`; never invents missing facts | — |
| `robots URL` | `--test PATH…`, `--agent googlebot` | per-crawler verdict and the matching rule | — |
| `robots-gen` | `--sitemap URL…`, `--no-ai-train`, `--no-ai-search`, `--disallow PATH…` | robots.txt text | test it with `robots` before publishing |
| `llms URL` | `--facts`, `--max-pages` | llms.txt draft and structure check | — |
| `presence URL` | `--brand` | Common Crawl captures (last 2 crawls), Wayback first and latest capture, Wikidata match | public services time out sometimes: "not measured" |
| `gsc CSV` | `--brand TERM…`, `--min-impressions` | striking distance, CTR gaps, question queries, brand share, cannibalisation (with query+page CSV), pages without clicks | — |
| `citations template` / `score` | `--prompts FILE`, `--engines`, `--runs 3`, `--out` | panel CSV / rates with 95 % Wilson intervals, wrong facts, most-cited domains | — |
| `logs FILE` | `--no-verify` | per crawler: hits, verified, spoofed, unverifiable (vendor publishes no IPs), status codes, top paths; AI referrals | — |
| `indexnow` | `--key` or env `INDEXNOW_KEY`, `--urls FILE`, `--cap 200`, `--send` | dry run by default; key-file check; refuses staging hosts and mixed hosts | — |
| `compare OLD NEW` | | Markdown: score changes, fixed / new / still-open findings | — |

## Finding format (report.json → findings)

```json
{"id": "SCHEMA-REQUIRED", "severity": "high", "area": "schema", "title": "…", "detail": "…",
 "evidence": ["… up to 15"], "evidence_total": 37, "fix": "references/04-structured-data.md",
 "who": "agent|developer|owner", "effort": "S|M|L", "pillars": ["seo","aeo","geo"], "tool": "audit"}
```

- Severity: critical > high > medium > low > info.
- Score per pillar = 100 − (25 per critical, 10 per high, 4 per medium, 1.5 per low).
- `plan` orders the findings by severity, then effort.

## Manual fallbacks (when a tool cannot measure)

- **Raw HTML:** `curl -sA "Mozilla/5.0 … Chrome/131" URL | less`.
- **As an AI crawler:** add `-A "… GPTBot/1.3 …"`. A 403 from a CDN for a spoofed agent is normal; check the CDN's bot
  settings and `logs` instead.
- **Speed:** pagespeed.web.dev (mobile), 2-3 runs; read field data separately from lab data.
- **Rich results:** search.google.com/test/rich-results.
- **Indexing:** Search Console URL Inspection; Bing URL Inspection.
