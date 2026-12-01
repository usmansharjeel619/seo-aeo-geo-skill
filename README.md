# SEO · AEO · GEO agent skill

An agent skill for Claude Code, OpenAI Codex, or any agent that reads `SKILL.md`. It makes a website rank in Google
and Bing **(SEO)**, appear in AI Overviews, AI Mode and Copilot **(AEO)**, and get cited by ChatGPT, Claude,
Perplexity and Gemini **(GEO)**.

**You run it once.** It asks every question at the start: site, mode of work, access, facts, markets, competitors,
AI policy, content and reporting. Then it works without stopping:

1. measures the site;
2. plans the work;
3. fixes in a safe order and verifies each fix;
4. re-measures and compares;
5. announces the changes to search engines;
6. hands over a report, an owner to-do list and a monitoring plan.

## What's inside: 15 tested tools

All the tools are behind one command-line entry point, `scripts/seo.py`. They need Python 3.9+ and the standard
library only. Playwright is optional.

```bash
python3 seo-aeo-geo/scripts/seo.py run https://example.com --brand "Example" --competitors https://rival.com/page
```

| Tool | What it finds |
|---|---|
| `run` | Everything below, in one go. Writes `report.md`, a shareable `report.html`, and `report.json` with SEO, AEO and GEO scores and a ranked action plan |
| `audit` | **https and hosts:** host redirects in one hop that keep the path and query string; HSTS.<br>**robots.txt:** a Google-accurate matcher; rules that block assets.<br>**Crawlers:** 23 search and AI crawlers, checked in robots.txt and with a live fetch; challenge pages; "AI bot gets no text".<br>**Sitemap:** HTML-instead-of-XML, http URLs, wrong or fake lastmod, redirects, noindex, blocked URLs.<br>**Errors:** soft 404s.<br>**Pages:** titles, descriptions, H1, canonical (missing, multiple, http, other host, not self), hreflang (codes, self, reciprocity, broken targets), noindex / nosnippet / max-snippet:0 / noarchive.<br>**Structured data:** JSON-LD parse errors and **Google's required properties**.<br>**Content:** answerability score; hidden prompt-injection text; filler phrases; thin content; articles without an author.<br>**Media and speed:** lazy-loaded LCP image, image dimensions, render-blocking JS, heavy HTML, mixed content.<br>**Links and trust:** broken internal links, About and Contact pages, entity consistency (one @id, one phone, sameAs) |
| `crawl` | Internal link graph: click depth, orphan pages, broken links, redirect chains, generic or empty anchors, pages missing from the sitemap |
| `render` | Raw HTML vs rendered page: what AI crawlers see vs what Google sees, and the title, canonical, robots and schema that JavaScript changes. Phone lab LCP, CLS and long tasks |
| `speed` | Field Core Web Vitals (CrUX) and PageSpeed, with your `GOOGLE_API_KEY`; lab fallback without a key |
| `content` | Answer-first openings, question headings with short answers, statistics, quotes, cited sources, tables, author and dates. **Gap against the competitor pages that rank** |
| `schema` / `schema-gen` | Validates against Google's rich-result requirements. Builds Organization and WebSite markup from confirmed facts, without inventing values |
| `robots` / `robots-gen` | Who your robots.txt lets in, with tests for real paths. Writes a robots.txt from your AI policy (search vs training, `__usage_ai-training`) |
| `llms` | An llms.txt draft built from the live site |
| `presence` | Pages in Common Crawl (the open corpus LLMs train on), Wayback history, Wikidata entity |
| `gsc` | From a Search Console CSV export: striking-distance queries, CTR gaps, question queries, brand share, cannibalisation |
| `citations` | AI-answer panel (prompts × engines × runs). Mention and citation rates with 95 % confidence intervals, wrong facts, most-cited domains |
| `logs` | Which crawlers really visit, checked against Google, Bing, OpenAI and Perplexity IP ranges; AI referrals |
| `indexnow` | Announces changed URLs. Dry run by default; daily cap; refuses staging hosts |
| `compare` | Before / after: fixed, new and still-open findings, and score changes |

**Tested:**

- `python3 seo-aeo-geo/scripts/seo.py selftest` runs 73 tests against local fixture websites, one with a known
  problem of every kind and one clean. No internet is needed. GitHub Actions runs them on Python 3.9-3.13.
- An independent code review found 33 bugs. Each was fixed and now has its own regression test.
- The tools were also run against a live bilingual (English and Arabic) site.
- A check that cannot be measured is reported as **"not measured"**, never as a pass.

## What the skill knows (December 2026)

The method comes from real work on a live bilingual e-commerce site. In four weeks it went to about 4× daily Google
clicks, about 2× indexed pages, 0 invalid product markup and its first ~1,900 AI-feature impressions. The method is
updated with current official guidance and large studies; all sources are in [`docs/RESEARCH.md`](docs/RESEARCH.md).

- **Being eligible for AI answers:**
  - Google's AI features run on Search: indexed, snippet allowed, and **Search Console → Search generative AI
    control** set to included.
  - ChatGPT, Claude and Perplexity need their *search* crawlers allowed, through the CDN too, and the text present in
    the raw HTML.
- **Search vs training crawlers:** blocking GPTBot, ClaudeBot or Google-Extended does not remove you from answers.
  The skill keeps the two decisions apart.
- **What gets cited:** titles and headings that match buyers' questions, answer-first passages, real numbers,
  quotes and sources, tables, a named author, honest dates, something only you can say, and mentions on other sites.
- **Myths it refuses to sell:**
  - llms.txt as a ranking lever;
  - FAQ rich results (ended on 7 May 2026);
  - a page per query variant;
  - self-ranking listicles;
  - date bumps;
  - hidden text for LLMs.

## Install

The skill is the `seo-aeo-geo/` folder.

```bash
git clone https://github.com/usmansharjeel619/seo-aeo-geo-skill.git
# Claude Code (all projects)
mkdir -p ~/.claude/skills && cp -r seo-aeo-geo-skill/seo-aeo-geo ~/.claude/skills/
# OpenAI Codex
mkdir -p ~/.codex/skills && cp -r seo-aeo-geo-skill/seo-aeo-geo ~/.codex/skills/
# optional: rendering and lab speed
pip install playwright && python -m playwright install chromium
```

**Any other agent:** tell it to read `seo-aeo-geo/SKILL.md` and follow it.

**Optional keys,** set by you in the environment and never typed into chat:

- `GOOGLE_API_KEY`: PageSpeed Insights and CrUX field data;
- `INDEXNOW_KEY`: IndexNow.

## Use

Ask your agent:

- "Use the seo-aeo-geo skill on https://example.com and make it rank."
- "Our site doesn't show up in ChatGPT or Google AI answers: https://example.com. Fix it."
- "Run the SEO check again and compare it with last month."

The agent asks its questions once, then works through to the end. Anything only you can do (signing in, DNS, CDN
settings, posting on your social accounts, approving go-live) goes to an owner to-do list with exact steps.

## Layout

```
seo-aeo-geo/
├── SKILL.md                    intake questions, non-stop workflow, phases, proof per step
├── scripts/
│   ├── seo.py                  the CLI (run, audit, crawl, render, speed, content, schema, …)
│   ├── audit.py                v1-compatible wrapper (= seo.py audit)
│   ├── seokit/                 the tools (net, page, robots, sitemap, audit, crawl, render, speed, content,
│   │                           schema, schemagen, llms, presence, gsc, citations, logs, indexnow, compare, report)
│   └── tests/                  fixture websites and the test suite
├── references/                 00 ground rules … 12 strategy, platforms.md, tools.md
└── templates/                  facts.json, prompts.txt, robots.txt, llms.txt, JSON-LD examples, report layout
```

## Ground rules the skill enforces

- **Staging first** (default mode). The owner approves going live. Back up before every live change.
- **Facts only.** No invented reviews, ratings, numbers, quotes, approvals or partner claims. No doorway or scaled
  pages and no filler. A person checks every generated title, description, JSON-LD field and alt text.
- **No secrets.** The agent never types passwords, keys or tokens.
- **Polite to the site.** Capped samples, delays, a request budget, a crawl that obeys robots.txt, no scraping of
  search result pages.

## License

MIT. See [LICENSE](LICENSE). Ideas from other open-source SEO skills are credited in `docs/RESEARCH.md`. No code was
copied.
