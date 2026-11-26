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
- **AI features:** the Generative AI features report (Google) and AI Performance (Bing Copilot citations).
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
- Ask ChatGPT, Perplexity, Gemini and Claude the buyers' top 5 questions. Is the site named or cited?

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
