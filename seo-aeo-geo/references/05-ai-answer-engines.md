# Step 4: AEO and GEO (AI answer engines)

AI systems quote sites that:

- they can reach,
- state facts plainly,
- answer questions in the words people ask,
- and whose company facts match everywhere.

On the reference site this produced 1,890 impressions in Google's AI features in under 4 weeks. Bing Copilot citations
took longer.

## 1. Let the AI crawlers in (ask the owner first)

| Crawler | Owner | Used for |
|---|---|---|
| Googlebot / Bingbot | Google / Microsoft | search, and AI Overviews and Copilot (they read the search index) |
| Google-Extended | Google | robots.txt control token only: use in Gemini apps and Vertex AI |
| GPTBot | OpenAI | training |
| OAI-SearchBot | OpenAI | ChatGPT search results |
| ChatGPT-User | OpenAI | fetches a page when a user asks |
| ClaudeBot | Anthropic | training |
| Claude-SearchBot | Anthropic | Claude search |
| Claude-User | Anthropic | fetches a page when a user asks |
| PerplexityBot | Perplexity | Perplexity search index |
| Applebot-Extended | Apple | robots.txt control token: Apple Intelligence |
| CCBot | Common Crawl | open web corpus used by many models |

- Check **both** your robots.txt and the CDN. Cloudflare's managed robots.txt and its "Block AI bots" / AI Crawl
  Control settings can block these crawlers without touching your own file; a staging zone here did exactly that. The
  audit flags `ROBOTS-CDN-MANAGED` and `ROBOTS-BLOCKS-AI`.
- State the policy in robots.txt: `Content-Signal: search=yes, ai-input=yes, ai-train=yes`. The owner chooses
  ai-train; ai-input covers answers grounded on your pages.
- A crawler user agent sent from your own machine may get a 403 or challenge from a CDN that verifies crawler IPs; that
  is normal. Use the CDN's bot analytics or the AI engines' own tools to confirm real access.

## 2. Make the content readable without JavaScript

See `02-technical.md`. A JavaScript-only page is invisible to most AI crawlers.

## 3. Answer-first FAQ blocks

- On every key service page and major category, add 3–5 real questions buyers ask. Find them in Search Console queries,
  sales emails and "People also ask".
- Answer each in 2–3 factual sentences that make sense on their own, without "as mentioned above". Include the entity
  name, the number, the place or the model.
- Provide every language. Add FAQPage markup built from the visible block (step 3).
- On the reference site: 34 questions on 9 service pages, then 3 for each guided shop category.

## 4. /llms.txt

Template: `templates/llms.txt`.

- Generate it from the live site so it never goes stale. It contains:
  - one sentence on what the company does, where, and since when;
  - the company facts;
  - the main pages grouped by topic, each with its title and a one-line description;
  - how to buy or start.
- Keep the "how to buy" lines tied to the real state; for example, show "order online" only while online orders are
  open.
- Serve it as `text/plain` at `/llms.txt`. A single-page-app fallback must not answer it with HTML.

## 5. One entity, same facts everywhere

- The company name (in every language), address, phone, email, registration number and logo must match on the
  website, the structured data, Google Business Profile, LinkedIn and partner/maker listings.
- On the reference site, three different office numbers turned up (website, a maker's partner list, Maps); the owner
  confirmed one and every source was corrected to it.
- For a product owned by a company, show the link both ways: on the product site, "A product of <Company>" with
  `parentOrganization`; on the company site, a page about the product linking to it.

## 6. Specific, citable content

- Use project references with names and cities, product families with model numbers, comparison guides ("A vs B vs
  C"), "how it works" steps, supported formats and channels, and delivery/return terms with numbers.
- Avoid marketing adjectives, and keep claims verifiable. An AI answer repeats a wrong claim confidently, so confirm
  every claim with the owner first.

## 7. Agent-ready pages

- Run PageSpeed Insights' Agentic Browsing audit; on the reference site it went from 2/3 to 3/3.
- Give dialogs an accessible name (cookie bar `aria-label="Cookie consent"`, chat widget).
- Label the main form for browser agents. The WebMCP attributes `toolname="request_quote"` plus `tooldescription` are
  optional. Never auto-submit.

## Measure

- Google Search Console → Generative AI features report (impressions per page).
- Bing Webmaster Tools → AI Performance (Copilot citations).
- Monthly, ask ChatGPT, Perplexity, Gemini and Claude the 5 questions buyers ask. Record whether the site is named or
  cited.
