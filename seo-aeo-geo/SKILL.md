---
name: seo-aeo-geo
description: Complete SEO + AEO + GEO engine for any website. Asks every question once at the start, then runs non-stop - measures the site with 15 bundled, tested tools (site audit, link crawl, raw-vs-rendered check, Core Web Vitals, structured-data validation, content answerability and competitor gap, AI-crawler access, Common Crawl/Wikidata presence, Search Console opportunities, AI-answer panel, server-log crawler check, IndexNow, before/after compare), fixes everything in a safe order, verifies each fix and hands over a report, an owner to-do list and a monitoring plan. Use when the user gives a website and wants it to rank higher in Google/Bing, appear in Google AI Overviews / AI Mode / Bing Copilot, or be cited by ChatGPT, Claude, Perplexity and Gemini; or asks for an SEO audit, technical SEO, schema, llms.txt, robots.txt, sitemap, hreflang, Core Web Vitals, AI visibility or "why doesn't my site show up".
---

# SEO · AEO · GEO: one run, everything done

Goal: make the site the best possible answer for its buyers in **Google and Bing (SEO)**, **AI Overviews, AI Mode,
Copilot and voice (AEO)**, and **ChatGPT, Claude, Perplexity, Gemini (GEO)**. These three goals share one foundation:
a site that crawlers can reach, that states real facts clearly and that others mention. There are no tricks.

This skill works like this:

1. **Ask everything once**: Phase 0.
2. **Work without stopping**: Phases 1-6.
3. **Hand over**: a report, an owner to-do list and a monitoring plan.

Read `references/00-ground-rules.md` first. It contains the safety rules and the non-stop protocol.

## Tools (all in `scripts/`, Python 3.9+, standard library; Playwright optional)

`python3 <skill>/scripts/seo.py <command>`. Every command is covered by `seo.py selftest`, which runs local fixture
sites and needs no internet. Full manual: `references/tools.md`.

| Command | What it gives you |
|---|---|
| `run URL` | **Everything below in one go.** Writes report.md, report.html, report.json (with a ranked plan), llms.txt.draft and schema from facts |
| `audit URL` | https, one-hop host redirects that keep the path and query string, robots.txt (Google-accurate matcher), 23 search and AI crawlers (robots.txt plus a live fetch), sitemap, soft 404, llms.txt, security headers, sampled pages (titles, descriptions, H1, canonical, hreflang, noindex / nosnippet / noarchive, JSON-LD validity and required properties, content answerability, hidden prompt-injection text, images and LCP hints, mixed content, broken links, trust pages, entity consistency) |
| `crawl URL` | internal link graph: click depth, orphan pages, broken links, redirect chains, generic anchors, pages missing from the sitemap |
| `render URL` | raw HTML vs rendered page (what AI crawlers see vs Google), phone lab LCP, CLS and long tasks (Playwright) |
| `speed URL…` | field Core Web Vitals (CrUX) and PageSpeed with `GOOGLE_API_KEY`; Playwright lab fallback without a key |
| `content URL --competitors URL…` | content answerability score and the gap against competitor pages that rank |
| `schema URL\|file` / `schema-gen facts.json` | validate JSON-LD against Google's requirements / build Organization and WebSite markup from confirmed facts |
| `robots URL --test PATH…` / `robots-gen` | who robots.txt lets in, test real paths / write robots.txt from the owner's AI policy |
| `llms URL` | an llms.txt draft built from the live site (optional extra) |
| `presence URL --brand` | Common Crawl captures (LLM training corpus), Wayback history, Wikidata entity |
| `gsc Queries.csv` | Search Console export: striking-distance queries, CTR gaps, question queries, cannibalisation |
| `citations template / score` | AI-answer panel: prompts × engines × runs, mention and citation rates with 95 % intervals |
| `logs access.log` | which crawlers really visit (verified against official IP ranges) and AI referrals |
| `indexnow --urls FILE [--send]` | announce changed URLs to Bing and other engines (dry run by default; daily cap; refuses staging hosts) |
| `compare OLD.json NEW.json` | before / after: fixed, new and still-open findings, and score changes |

The scores (SEO, AEO, GEO, overall) are 100 minus weighted findings. They show progress; they are not Google's
opinion. Anything a tool could not measure is reported as **not measured**, never as a pass.

---

## Phase 0: intake. Ask everything now, in one go.

Before any work, ask the user **all** of the questions below in **one** message. In Claude Code, use AskUserQuestion
with 4 questions per call and send the rest as a numbered list in the same turn. Offer a default for each question and
accept "use defaults". Fill in what you can find yourself (the facts on the site, the platform, the languages) and ask
only for confirmation. Save the answers to `seo-work/intake.md` and the confirmed facts to `seo-work/facts.json`
(template: `templates/facts.json`).

1. **Site and money pages.** The URL, and which pages earn money (shop, quote form, booking, sign-up)? Do you own
   this site? If not, use competitive mode: audit and report only, no fixes and no score.
2. **Mode of work.** (a) report only; (b) **fix on staging or preview, and I approve going live** (default);
   (c) fix live directly, with backups. Where are the staging site, the code repository or the CMS?
3. **Access the agent may use.** Code or CMS, hosting or server logs, CDN (Cloudflare), Google Search Console, Bing
   Webmaster Tools, GA4, Google Business Profile, and a browser that is already signed in. The agent never types
   passwords. List what is available, and say whether `GOOGLE_API_KEY` or an IndexNow key is set in the environment.
4. **Business facts.** Confirm or correct what was found: name in every language, legal name, address, phone, e-mail,
   registration number, founding year, areas served, opening hours, and official profiles (LinkedIn, YouTube,
   X, Google Maps). The facts are published exactly as you confirm them.
5. **Markets and buyers.** Countries and cities, languages, the top 5-10 products or services, and the questions buyers
   actually ask (from sales e-mails or calls).
6. **Competitors.** 3-5 competitor sites or pages that rank for your main searches.
7. **AI policy.** Allow AI search and answer crawlers (OAI-SearchBot, Claude-SearchBot, PerplexityBot,
   Meta-WebIndexer)? Recommended: **yes**. Allow AI training (GPTBot, ClaudeBot, Google-Extended, CCBot)? This is
   the owner's choice and has no effect on citations. Stay included in Google AI Overviews and AI Mode? Recommended:
   **yes**.
8. **Content.** May the agent write new text (FAQ answers, guides, comparison pages, product descriptions) for your
   review? What original material exists that nobody else has: your own data, prices, project references, photos,
   experts to quote? Are there topics, claims or services that must **never** be mentioned?
9. **Off-site.** Who can publish on the company's LinkedIn, YouTube or Business Profile? Is there a budget for PR or
   directories? The agent prepares texts; the owner posts.
10. **Reporting.** Where should the log and report go: the repository, a docs page or a task tool? How often should the
    checks run (weekly is the default)? Is there a Search Console export (Queries.csv / Pages.csv) to analyse?

After the answers, say in one line what will happen next and **start**. Do not ask anything else for the rest of the
run.

### The non-stop contract (Phases 1-6)

- **Never stop to ask.** When something is unclear, take the safest reasonable default, write it under
  "Assumptions" in `seo-work/log.md`, and continue.
- **Some actions need the owner:** signing in, DNS, CDN settings in the owner's account, paid tools, posting on
  social accounts, and going live in mode (b). Write each one to `seo-work/owner-actions.md` with exact,
  copy-paste-ready steps, and continue with the next item.
- **A tool fails or a check cannot be measured:** record "not measured" and why, use the manual fallback from
  `references/tools.md`, and continue.
- **Stop early only** if continuing would break a ground rule: data loss, a live change without approval in modes
  (a) or (b), or publishing an unconfirmed claim. In that case finish everything else first.

## Phase 1: measure (baseline)

```bash
mkdir -p seo-work && cd seo-work
python3 <skill>/scripts/seo.py run https://example.com --brand "Brand" --facts facts.json \
    --competitors https://rival1.com/page https://rival2.com/page [--gsc Queries.csv] --out baseline
```

- Read `baseline/report.md`. Confirm the critical and high findings by hand: `curl -sA "<browser UA>" URL` for raw
  HTML, and the page in a browser. Tools give evidence; you give the verdict.
- Identify the platform (the report states it) and read its section in `references/platforms.md`.
- If you have dashboard access, record the baseline from `references/01-audit.md`: Search Console (performance,
  indexing, the **Search generative AI control setting**, the Generative AI performance report), Bing (AI
  Performance), GA4 (AI Assistant channel) and Business Profile.
- Run `seo.py gsc` on any Search Console export. Striking-distance queries, CTR gaps and question queries decide the
  content work.
- Fill the AI-answer panel baseline (`seo.py citations template`, `references/10-monitoring.md`), or list it as an
  owner action.

## Phase 2: plan

`report.json` → `plan` is the order of work: severity first, quick wins before big jobs. Add the strategy items from
`references/12-strategy.md`: winnable queries, intent, which page answers which query, and gaps found in the
competitor comparison. Write `seo-work/plan.md`. For each item, record the finding, the fix, who does it (agent,
developer or owner), the check that proves it, and the reference file.

## Phase 3: fix, in this order, verifying each step

| # | Area | Reference | Proof the step is done |
|---|---|---|---|
| 1 | Crawl and index: one https host, robots.txt, sitemap, real 404s, canonical, hreflang, **text in the raw HTML** | `02-technical.md` | `seo.py audit` shows no technical critical or high findings; `render` shows ≥ 90 % of the text in raw HTML |
| 2 | AI access: search and answer crawlers allowed (robots.txt **and** CDN), no nosnippet / noarchive on pages meant to be cited, training policy as the owner chose | `05-ai-answer-engines.md` | `seo.py robots URL` and the crawler table in the audit |
| 3 | On-page: titles, descriptions, one H1, question-matching headings, internal links, every language | `03-on-page.md` | `audit` on-page findings gone; `crawl` has no orphans or broken links |
| 4 | Structured data: Organization / LocalBusiness with one @id, WebSite, BreadcrumbList, Product + Offer (only with a visible price), Article with author; built from the facts | `04-structured-data.md` | `seo.py schema URL` exits 0; Rich Results Test (owner action if no browser) |
| 5 | Content for answers: answer first, real buyer questions with 40-60 word answers, numbers, sources, tables, author, honest dates, a non-commodity fact per key page; fill the competitor gaps | `03-on-page.md`, `05-ai-answer-engines.md`, `12-strategy.md` | `seo.py content URL --competitors …` score ≥ 70 and the gap list is empty or explained |
| 6 | Shops: merchant listings markup, then the feed | `06-feeds.md` | Search Console Merchant listings valid |
| 7 | Speed: phone LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 | `08-speed.md` | `seo.py speed` / `render` lab numbers; field data after 28 days |
| 8 | Off-site: Business Profile, consistent facts everywhere, earned mentions, Wikidata if notable | `09-off-site.md` | owner-actions.md has exact texts; `presence` result |
| 9 | Indexing: sitemaps submitted, key pages inspected, IndexNow for changed URLs | `07-indexing.md` | `seo.py indexnow --send` log, Search Console |

Rules for every fix:

- Use the ground rules: staging first in mode (b), back up before live changes, never invent facts, write every
  language in the same change, and have a person check generated titles, descriptions, JSON-LD and alt text.
- After each step, re-run the check named in the table (`seo.py audit URL --pages <changed URLs>` is fast), and log
  the before and after.
- In mode (b), deploy every fix to staging and keep a running "ready for go-live" list. Ask for one go-live approval
  at the end.

## Phase 4: verify

Run `seo.py run` again into `after/`, then `seo.py compare baseline/report.json after/report.json > compare.md`.
Every finding that is still open needs a reason: it is waiting for the owner, it is not applicable, or it will be
picked up later.

## Phase 5: announce and index

- Send IndexNow for the changed URLs, in every language: dry run first, then `--send`.
- Resubmit the sitemaps.
- Request indexing for up to about 10 key pages a day in Search Console. If there is no access, add this to
  owner-actions.md.

## Phase 6: hand over and keep it improving

Deliver:

- `after/report.html` (shareable);
- `compare.md`;
- `owner-actions.md`, ordered, with exact steps;
- the content that was written;
- `seo-work/log.md`;
- a monitoring plan from `references/10-monitoring.md`.

Set up a weekly check if the environment allows scheduling: `seo.py run` plus `compare`, the Search Console numbers
and the AI panel once a month. Never judge a fix in the same week: Google needs 1-4 weeks, and Core Web Vitals field
data needs 28 days.

## Before you finish

Check `references/11-mistakes.md` (real failures, each of which cost a day or more) and the myths list in
`references/05-ai-answer-engines.md`.

- Do not sell llms.txt, FAQ schema or Content-Signal as ranking levers.
- Do not make a page for every query variant.
- Do not publish self-promotional "best X" lists.
- Do not bump dates without real changes.
- Do not hide text aimed at AI.
