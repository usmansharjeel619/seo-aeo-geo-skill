# Monitoring

Check weekly, act on what changed, and record the same numbers each time so trends are visible.

- Search Console data runs 2–3 days behind.
- Weekends always dip; in Saudi Arabia that is Friday–Saturday.
- Allow 1–4 weeks for Google to pick up a change and 28 days for speed data.

## Weekly

- **Search Console Performance (28 days and 7 days):**
  - clicks, impressions, CTR, average position
  - clicks per day against the previous week
  - top pages and queries
- **Queries at positions 8–30** with real impressions: candidates for the next content work (guides, FAQ, titles).
- **Page indexing:** indexed and not-indexed counts; any new reason other than the expected ones.
- **Sitemaps:** last read date and discovered count, in Google and Bing.
- **Product snippets / Merchant listings / FAQ:** valid and invalid counts; validation status for each issue.
- **AI features:** Search Console → Generative AI performance report (impressions; no clicks or queries) and Bing →
  AI Performance (citations, grounding queries, citation share).
- **Automated check:** `seo.py run <site> --out week-NN` and then `seo.py compare week-PREV/report.json
  week-NN/report.json`. Act on anything new.
- **IndexNow job log:** URLs sent per day, no errors.
- **Live spot check:**
  - `python3 scripts/audit.py <site> --max-pages 10`
  - robots.txt, llms.txt, sitemap and key pages return 200 with text in the raw HTML
  - AI crawler user agents get 200
  - no new errors in the server log

## Monthly

- Core Web Vitals (mobile and desktop), plus PageSpeed field data for the home, a listing and a detail page.
- A site crawl (Ahrefs Webmaster Tools Site Audit): broken links, redirects, hreflang, titles.
- Bing recommendations and the Search Console Links report.
- Brand search on Google, Bing and DuckDuckGo: do old pages, a wrong address or old ads still show?
- **AI answer panel.** AI answers change from run to run, so measure rates:
  1. `seo.py citations template --prompts prompts.txt` creates the panel: 10-20 buyer prompts per language ×
     ChatGPT, Perplexity, Google AI Mode, Gemini, Copilot, Claude × 3 runs, logged out or in a clean profile.
  2. Fill in mentioned (y/n), cited our URL (y/n), cited URLs and wrong facts.
  3. `seo.py citations score panel.csv` gives mention and citation rates with 95 % intervals, plus the most-cited
     domains. These are where to earn mentions.
- **Analytics.** GA4 AI Assistant channel plus a custom rule for perplexity.ai and claude.ai; `utm_source=chatgpt.com`;
  `seo.py logs access.log` for verified crawler visits and AI referrals.
- **Search Console Queries.csv** → `seo.py gsc`: new striking-distance and question queries feed the next content
  work.

## Numbers to record each time

- clicks, impressions, CTR and position (28 days)
- indexed pages and sitemap discovered
- merchant listings valid
- AI-feature impressions and Copilot citations
- mobile LCP and CWV URL counts
- external links

## Yardstick from the reference site

A bilingual shop of about 40 pages and 1,000 products, from launch to week 4:

| Measure | Start | Week 4 |
|---|---|---|
| Google clicks per day | 3–5 | about 15 |
| Average position | 10.7 | 8.5 |
| Indexed pages | ~1,190 | ~2,180 |
| Sitemap URLs | 196 (http, old) | 2,248 (https, both languages) |
| Merchant listings | 4 errors | 15 valid, 0 invalid |
| Google AI-feature impressions | n/a | ~1,900 |
| Mobile URLs with poor CWV | 6 | 0 |
| Lighthouse SEO | 85 | 100 |
