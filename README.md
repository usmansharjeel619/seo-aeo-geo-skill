# SEO · AEO · GEO agent skill

An agent skill for Claude Code, OpenAI Codex or any agent that reads `SKILL.md`. Give it a website link, and it:

1. **Audits** the site: a bundled, dependency-free Python script checks host and redirects, robots.txt, the sitemap,
   soft 404s and llms.txt, crawler access for 12 search and AI crawlers, and a sample of pages (titles, descriptions,
   H1, canonical, hreflang, structured data, FAQ markup, Open Graph, JavaScript-only content, speed). It then adds the
   manual dashboard checks.
2. **Reports** the findings ranked by severity, with the fix, the effort and who must act, and asks the owner only the
   decisions an agent should not make.
3. **Fixes everything** in a safe order: technical, on-page, structured data, AI answer engines, feeds, indexing, speed,
   off-site. Each step has a check that proves it worked.
4. **Monitors** weekly and monthly with the same numbers, so progress is measurable.

The three goals:

- **SEO**: rank in Google and Bing.
- **AEO** (answer engine optimisation): be the answer in Google AI Overviews, Bing Copilot and voice assistants.
- **GEO** (generative engine optimisation): be read and cited by ChatGPT, Claude, Perplexity and Gemini.

The method comes from real work on a live bilingual (English + Arabic) e-commerce site. In under four weeks after launch
it went to roughly 4× daily Google clicks, about 2× indexed pages, 0 invalid product markup, 0 "poor" mobile Core Web
Vitals URLs and its first ~1,900 impressions in Google's AI features. The mistakes that cost time there are written
down in `references/11-mistakes.md` so you don't repeat them.

## Install

The skill is the `seo-aeo-geo/` folder.

**Claude Code**

```bash
# personal (all projects)
git clone https://github.com/usmansharjeel619/seo-aeo-geo-skill.git
mkdir -p ~/.claude/skills && cp -r seo-aeo-geo-skill/seo-aeo-geo ~/.claude/skills/
# or per project: copy it to <project>/.claude/skills/seo-aeo-geo
```

**OpenAI Codex**

```bash
mkdir -p ~/.codex/skills && cp -r seo-aeo-geo-skill/seo-aeo-geo ~/.codex/skills/
```

**Any other agent:** tell it to read `seo-aeo-geo/SKILL.md` and follow it.

## Use

Ask your agent, for example:

- "Audit https://example.com for SEO, AEO and GEO and give me the plan."
- "Our site doesn't show up in ChatGPT or Google. Here's the link: https://example.com. Fix it."
- "Run the SEO audit again on https://example.com and compare with last month."

Or run the audit script yourself (Python 3.9+, standard library only):

```bash
python3 seo-aeo-geo/scripts/audit.py https://example.com --max-pages 20 --out ./seo-audit
python3 seo-aeo-geo/scripts/audit.py https://example.com --pages https://example.com/ https://example.com/pricing   # re-check pages
```

The script writes `report.md` and `report.json` into the output folder. It is polite by design: a capped page sample
(default 20) and a 1-second delay between requests.

## What is inside

```
seo-aeo-geo/
├── SKILL.md                      workflow the agent follows
├── scripts/audit.py              the auditor (no dependencies)
├── references/
│   ├── 00-ground-rules.md        safety: staging first, backups, facts only, no secrets
│   ├── 01-audit.md               automated + manual baseline
│   ├── 02-technical.md           hosts, robots.txt, sitemap, canonical, hreflang, 404s, JS rendering
│   ├── 03-on-page.md             titles, descriptions, headings, landing pages, links, blog, second language
│   ├── 04-structured-data.md     Organization, WebSite, Product, SoftwareApplication, FAQPage, BlogPosting
│   ├── 05-ai-answer-engines.md   AI crawlers, Content-Signal, llms.txt, answer-first FAQ, entity, agent-ready
│   ├── 06-feeds.md               merchant listings and Merchant Center feed (shops)
│   ├── 07-indexing.md            Search Console, Bing, IndexNow
│   ├── 08-speed.md               Core Web Vitals fixes with measured effects
│   ├── 09-off-site.md            Business Profile, profiles, citations, links
│   ├── 10-monitoring.md          weekly / monthly checklists and a yardstick
│   ├── 11-mistakes.md            lessons that each cost a day or more
│   └── platforms.md              Odoo, WordPress, Shopify, React/Vite SPA, Next.js, static, Cloudflare
└── templates/                    robots.txt, llms.txt, JSON-LD examples, audit-report layout
```

## Ground rules the skill enforces

- **Staging first;** the owner approves anything that goes live. Back up before every live change.
- **Facts only:** no invented reviews, ratings, numbers, approvals or partner claims; no doorway pages; no filler.
- **No secrets:** the agent never types passwords, keys or tokens. The owner signs in to Search Console, Bing and the
  CDN.
- **Polite to the live site:** sampled checks, no full crawls from scripts, search tool quotas respected.

## License

MIT. See [LICENSE](LICENSE).
