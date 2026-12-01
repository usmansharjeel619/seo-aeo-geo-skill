# Step 0: baseline audit

Record the starting numbers before changing anything, so every later fix can be measured. On the reference site the
first audit found 9 real problems in one afternoon.

## 1. Automated part

```bash
python3 scripts/seo.py run https://example.com --brand "Brand" --facts facts.json --out baseline
```

`run` combines audit, crawl, render, speed, presence, llms and schema-gen. Read `baseline/report.md`, then confirm each
critical and high finding by hand. The audit part checks:

| Area | Checks |
|---|---|
| Host | main https address; http / www / non-www variants reach it in one 301 hop |
| robots.txt | present, not HTML, CDN-managed or not, Sitemap line, Content-Signal |
| Crawlers | for 12 search and AI crawlers: does robots.txt allow `/`, and does a request with that user agent get 200 |
| Sitemap | readable XML (not an HTML fallback), sitemap index, https only, same host, lastmod coverage |
| Errors | a made-up URL must return 404, not 200 (soft 404) |
| llms.txt | present as plain text |
| Pages | status, noindex, title and description (missing, length, duplicates), H1 count, canonical (missing / other host / http), hreflang (x-default, reciprocity), `<html lang>`, more than one `<html>`, text in the raw HTML (JavaScript-only pages), JSON-LD types and parse errors, Product without offers, FAQPage presence, Open Graph, images without alt, CDN e-mail obfuscation, http:// links, generator tag, viewport, response time |

Limits to keep in mind:

- The live crawler test is indicative only. A CDN may challenge a spoofed crawler user agent from a non-crawler IP, so
  confirm with Search Console URL Inspection and Bing.
- It samples pages and does not crawl everything. Use a site crawler for full coverage.

## 2. Manual part

### Fetch the basics yourself

Use a browser user agent; CDNs block default script user agents.

```bash
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
curl -sA "$UA" https://example.com/robots.txt
curl -sA "$UA" https://example.com/sitemap.xml | head -50
curl -sA "$UA" https://example.com/ | grep -iE "<title|name=\"description|rel=\"canonical|hreflang|ld\+json|<h1|<html"
curl -sIA "$UA" http://www.example.com/           # one 301 to https://example.com/ ?
```

### Platform leaks

Look for:

- pages that expose the software version
- test pages
- empty blog or jobs pages
- public staff-login or admin pages in the sitemap

### Dashboards (owner's accounts; the agent reads them in a signed-in browser)

| Tool | Record |
|---|---|
| Google Search Console → Settings | **Search generative AI control = included** (otherwise no AI Overviews or AI Mode) |
| Google Search Console | clicks, impressions, CTR and average position (28 days); indexed and not-indexed counts with reasons; sitemap "discovered" count; Core Web Vitals groups; enhancements (product snippets, merchant listings); Generative AI features report |
| Bing Webmaster Tools | sitemap status, SEO recommendations, AI Performance (Copilot citations) |
| PageSpeed Insights (mobile) | home, a category or listing page, a detail page: field LCP, FCP, CLS, INP and TTFB; the LCP element; Agentic Browsing audit |
| Rich Results Test / validator.schema.org | 2–3 pages per language |
| Ahrefs Webmaster Tools (free) | Site Audit (broken links, redirects, hreflang, duplicate titles), backlinks. The free plan has 5,000 crawl credits a month, so cap the crawl. |

### Brand and AI check

- Search the brand on Google, Bing and DuckDuckGo. Bing and DuckDuckGo often keep an old site's pages much longer.
- Ask ChatGPT, Perplexity and Gemini about the business and its main service. Note whether they know it and which
  sources they cite.

## 3. Write the baseline down

Copy these numbers into the log with the date; you will compare against them in every later check.

- clicks, impressions, CTR and position (28 days)
- indexed pages and sitemap URLs
- merchant listings valid / invalid
- AI-feature impressions and Copilot citations
- mobile LCP and CWV URL counts
- external links
- the Lighthouse SEO score
