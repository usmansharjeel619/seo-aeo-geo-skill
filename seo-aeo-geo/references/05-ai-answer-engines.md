# Step 4: AEO and GEO (AI answer engines)

AI answers are chosen in two steps:

1. **Retrieval.** The engine searches its index (Google's index, Bing's index, or the engine's own crawl).
2. **Selection.** It picks passages it can quote.

A page is cited only if:

- it is in that index;
- it is allowed to be shown;
- it states the answer plainly;
- the brand is known from other sites.

Google says it directly: optimising for its AI features "is still SEO". Its May 2026 AI optimisation guide says there
are "no additional technical requirements".

Evidence and sources are in `docs/RESEARCH.md` in the repository, checked 2026-12-01.

## 1. Be eligible

| Engine | What decides eligibility | Check |
|---|---|---|
| Google AI Overviews / AI Mode | indexed, snippet allowed, **and the site is included under Search Console → Settings → Search generative AI control** (rolled out worldwide on 31 Aug 2026) | URL Inspection; that setting = included; no `nosnippet`, no `max-snippet:0` on pages meant to be cited |
| Bing Copilot | Bing index; `NOARCHIVE` keeps content out of Copilot answers; `NOCACHE` limits it to URL, title and snippet | `audit` flags NOARCHIVE / NOSNIPPET |
| ChatGPT search | **OAI-SearchBot** allowed (changes take about 24 h); results come from its own retrieval, which rarely matches Google or Bing | robots.txt and CDN |
| Claude | **Claude-SearchBot** (search index) and Claude-User (user fetches) | robots.txt and CDN |
| Perplexity | **PerplexityBot** (index; not used for training) and Perplexity-User | robots.txt and CDN; Cloudflare Bot Fight Mode cannot be bypassed with a WAF rule |
| Apple (Siri, Safari, Apple Intelligence answers) | **Applebot**; if robots.txt does not name it, it follows Googlebot's rules; opt out of AI answers with `nosnippet` | robots.txt |
| Meta AI | **Meta-WebIndexer** (search and citations); Meta-ExternalAgent is training | robots.txt |
| DuckDuckGo DuckAssist | DuckAssistBot | robots.txt |

## 2. Crawlers: citations vs training (the owner decides training)

| Crawler | Used for | Blocking it… |
|---|---|---|
| Googlebot, Bingbot, Applebot | search **and** the AI features built on search | removes you from search and AI answers |
| OAI-SearchBot, Claude-SearchBot, PerplexityBot, Meta-WebIndexer, DuckAssistBot | AI search answers and citations | removes you from that assistant's answers |
| ChatGPT-User, Claude-User, Perplexity-User, Meta-ExternalFetcher | fetching a page a user asked about (may ignore robots.txt) | stops live fetches |
| GPTBot, ClaudeBot, CCBot, Meta-ExternalAgent, Bytespider | model training | only stops future training; **no effect on citations** |
| Google-Extended, Applebot-Extended | robots.txt tokens, not crawlers: training and grounding for Gemini apps / Vertex AI and Apple models | **no effect on Google Search, AI Overviews or AI Mode** |
| `__usage_ai-training` | cross-vendor training opt-out group (IETF draft, Oct 2026). Anthropic honours it; Google plans to in early 2027. `User-agent: *` does not match it | training only |
| OAI-AdsBot, GoogleOther | ad landing-page checks, Google research and development | — |

- **Default recommendation:** allow every search and answer crawler, even when the owner refuses training.
- `seo.py robots-gen --no-ai-train` writes exactly that. It keeps the per-bot training blocks, because those work today,
  and adds the `__usage_ai-training` group.
- **Check the CDN as well as robots.txt.** Cloudflare's managed robots.txt, "Block AI bots" and AI Crawl Control
  can block crawlers without anyone touching the file.
  - A crawler user agent sent from your own machine often gets a 403 or a challenge. That is normal.
  - Prove real access from server logs: `seo.py logs` checks each hit against the vendors' published IP ranges.
- `Content-Signal: search=yes, ai-input=yes, ai-train=no` is a harmless statement of intent. No major engine has
  said it honours it, so never present it as a control.

## 3. Content must be in the raw HTML

AI crawlers fetch JavaScript files but do not run them (Vercel/MERJ log study). Google and Apple do render. A
client-rendered page is blank to ChatGPT, Claude and Perplexity. Run `seo.py render URL`: at least 90 % of the
rendered text must already be in the raw HTML. Fixes are in `02-technical.md` and `platforms.md`.

## 4. Write pages that answer, for people

What the evidence supports:

- **Titles, H2s and opening paragraphs that match the questions people ask.** A 2026 study of 158k ChatGPT answers
  found this was the only page property that mattered within a site. Find the real questions in Search Console
  (`seo.py gsc` → question_queries), in sales e-mails and in People also ask.
- **Answer first.** One to three sentences under the H1 say what the page offers, for whom, where, and the key number.
  Each question heading is followed by a 40-60 word answer that makes sense on its own. Avoid "as mentioned above".
- **Statistics, named quotations and cited sources.** In the GEO paper (KDD 2024) these were the best methods: up
  to +30-40 % visibility in generative answers. Every number and quote must be real and attributed.
- **Lists and tables** for specs, steps and comparisons. **Do not hide key answers only in tabs, PDFs or images**
  (Bing's guidance).
- **Non-commodity content.** Every key page needs at least one fact, number, photo or experience that only this
  business can state: its own prices, stock, lead times, project references, test results. Google calls this
  "non-commodity"; the video calls it "information gain". It is what an AI cannot get elsewhere.
- **Cover the follow-up questions on the same page.** AI engines expand a query into sub-questions ("query fan-out").
  Answer the obvious next questions in sections of the page. **Never make a page per variant**: Google treats that as
  scaled content abuse.
- **Trust.** A named author with a bio and profile link, an About page with real company facts, visible sources, and
  honest dates. Change `dateModified` only when the content really changed.
- **One topic per URL, essential facts near the top, consistent entity names** (Bing's guidance).

`seo.py content URL --competitors <pages that rank>` scores these signals and lists what the ranking pages have and
this page lacks.

## 5. One entity, the same facts everywhere

- Company name (in every language), address, phone, e-mail, registration number and logo must match on the site, in
  the structured data (one `@id`), on Google Business Profile, LinkedIn, partner and maker listings, Wikidata and
  directories. `audit` flags different phones and several `@id`s.
- `sameAs` lists the official profiles.
- If the business is notable (press, registrations, awards), a Wikidata item that names the official website (P856)
  links it to the knowledge graphs. `seo.py presence` checks this. Use real, citable sources only.

## 6. Be mentioned (the off-site lever for AI)

- Brand mentions on other sites correlate with AI Overview visibility far more than links do (Ahrefs, 75k brands:
  0.66 against 0.33 for Domain Rating).
- AI engines prefer **earned media**: independent reviews, press, comparison sites, industry associations, YouTube,
  and real forum participation. Brand pages win mainly for transactional queries (price, buy, stock).
- Practical steps are in `09-off-site.md`. Inauthentic or seeded mentions do not work and break policies.

## 7. llms.txt (optional, honest status)

- No major engine has said it reads llms.txt, and Google says it ignores it.
- In a log study of 137k sites, 97 % of llms.txt files received zero requests in a month. The few fetches were mostly
  GPTBot and coding agents.
- It is cheap and harmless, and some developer and agent tools read it. Generate it from the live site
  (`seo.py llms URL`), serve it as `text/plain`, and keep it truthful.
- Never report it as an AI-visibility fix.

## 8. Agent-ready pages

- Give buttons, links and form fields accessible names.
- Label dialogs (cookie bar, chat).
- Keep the main action (buy, quote, book) a real `<a>` or `<button>` in the HTML. Never auto-submit.
- Lighthouse 13 has an experimental "Agentic Browsing" category; run it when available.

## 9. Measure (rates, not single checks)

- **Google:** Search Console → Generative AI performance report. It shows AI Overviews and AI Mode impressions by
  page, country and date, but no clicks and no queries. Data starts around 18 May 2026.
- **Bing:** Webmaster Tools → AI Performance. It shows citations, cited pages, grounding queries and citation share.
  The grounding queries are content ideas.
- **Visits:**
  - GA4 has an "AI Assistant" channel. Add a custom rule for `perplexity.ai` and `claude.ai`, because Perplexity
    lands in Referral.
  - ChatGPT links carry `utm_source=chatgpt.com`.
  - `seo.py logs` counts AI referrals from server logs.
- **Answer panel:**
  - AI answers differ in more than 99 % of repeated runs, so measure the **share of runs** that mention or cite the
    brand.
  - Use 10-20 buyer prompts per language × 6 engines × 3 runs, logged out, every month:
    `seo.py citations template`, then `score`.

## 10. When an AI answer is wrong about the business

1. Correct the page and anything that repeats the wrong fact: profiles, directories, Wikidata. Then request a
   recrawl.
2. If it is urgent, the Search Console Removals tool hides a URL for about 6 months.
3. If a syndication partner's copy gets the credit, ask them to add noindex or a canonical to yours.
4. Send feedback with the link under the AI answer, and keep the evidence in the log.

## Myths. Do not do these, and do not sell them.

1. "llms.txt gets you into ChatGPT, Google AI or Perplexity." There is no evidence, and Google ignores it.
2. "You need special schema or FAQ markup for AI Overviews." Google says no. Schema earns rich results, not AI
   inclusion.
3. "FAQ schema gives FAQ rich results." Google stopped showing them on 7 May 2026. HowTo results ended in 2023.
4. "Blocking Google-Extended removes you from AI Overviews." It does not. Use the Search Console control or
   nosnippet.
5. "Blocking GPTBot or ClaudeBot hides you from ChatGPT or Claude answers." It does not. Those are training bots.
6. "Content-Signal controls AI use." No major engine has committed to it.
7. "Chunk pages into tiny pieces or write a separate version for AI." Google says no. Write clear sections for
   people.
8. "Make a page for every long-tail or fan-out question." That is scaled content abuse.
9. "Rank in the top 10 and you will be in the AI Overview." In 2026 only about 38 % of cited pages ranked in the top
   10.
10. "Keyword stuffing or 'AI-engineered' wording helps." It gave about no gain in the GEO paper, and Bing now treats
    it as abuse.
11. "Self-ranking 'best X' listicles are a safe hack." They gave short-term lifts, then fell 30 % month-on-month, with
    reports of demotions.
12. "Bump the date to look fresh." Google says not to.
13. "Hidden instructions for LLMs in the page." This is prompt injection and a spam-policy violation. `audit` flags
    it.
14. "One prompt check shows our AI ranking." Measure rates over repeated runs.
15. "Buy or seed mentions." Only genuine earned mentions correlate.
