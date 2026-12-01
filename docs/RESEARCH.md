# Research behind version 2 (checked 2026-12-01)

The skill's rules are based on official documentation first, then large studies. Each rule below has a label:

- **OFFICIAL**: the vendor's own documentation.
- **LARGE**: a study of more than 10,000 sites, URLs or answers, or a peer-reviewed paper.
- **SMALL**: a single site or a vendor anecdote.
- **OPINION**: commentary, with no data behind it.

Re-check the OFFICIAL items before relying on them; vendors change these pages often.

## Google Search and AI features

| Rule | Evidence | Source |
|---|---|---|
| AI Overviews and AI Mode run on Search: indexed and snippet-eligible pages only; "no additional technical requirements"; optimising for them "is still SEO" | OFFICIAL | developers.google.com/search/docs/fundamentals/ai-optimization-guide (May 2026); …/appearance/ai-features |
| Search Console "Search generative AI control" can exclude a site from AI Overviews, AI Mode and Discover AI; worldwide since 31 Aug 2026 | OFFICIAL | developers.google.com/search/docs/fundamentals/gen-ai-controls |
| Google-Extended controls Gemini app and Vertex training and grounding, not Search or AI Overviews | OFFICIAL | same |
| `__usage_ai-training` robots group: Google will support it in early 2027; `User-agent: *` does not match it | OFFICIAL + IETF draft | same; ietf.org/archive/id/draft-kelley-aipref-training-preference-signal-00.html |
| Myths Google rejects: llms.txt, special markup or Markdown copies, chunking, a page per fan-out query (scaled content abuse), seeking inauthentic mentions | OFFICIAL | ai-optimization-guide |
| Attribution: clear sourcing, author and About pages, current facts; "avoid changing a page's date unless the content has substantially changed" | OFFICIAL | …/fundamentals/gen-ai-attribution-factuality (Nov 2026) |
| FAQ rich results stopped on 7 May 2026; HowTo removed 2023; several types retired June 2025 | OFFICIAL | developers.google.com/search/updates; …/blog/2025/06/simplifying-search-results |
| Spam policies apply to AI responses; AI-generated content must be fact-checked, including titles, descriptions, structured data and alt text | OFFICIAL | …/fundamentals/using-gen-ai-content (Oct 2026); search updates log |
| Core Web Vitals at p75: LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 | OFFICIAL | web.dev/articles/defining-core-web-vitals-thresholds |
| Generative AI performance report: impressions only, no clicks or queries | OFFICIAL | developers.google.com/search/blog/2026/06/gen-ai-performance-reports |

## Other engines

| Rule | Evidence | Source |
|---|---|---|
| OAI-SearchBot controls ChatGPT search inclusion; GPTBot is training only; ChatGPT-User handles user fetches; OAI-AdsBot checks ad landing pages | OFFICIAL | developers.openai.com/api/docs/bots |
| Claude-SearchBot (search), ClaudeBot (training), Claude-User; Anthropic honours `__usage_ai-training` | OFFICIAL | support.claude.com/en/articles/8896518 |
| PerplexityBot (index, not training) and Perplexity-User | OFFICIAL | docs.perplexity.ai/docs/resources/perplexity-crawlers |
| Applebot powers Apple AI answers (opt out with nosnippet) and follows Googlebot rules if not named; Applebot-Extended is the training token | OFFICIAL | support.apple.com/en-us/119829 |
| Meta-WebIndexer (AI search and citations), Meta-ExternalAgent (training), Meta-ExternalFetcher | OFFICIAL | developers.facebook.com/docs/sharing/webmasters/web-crawlers |
| Bing guidelines name GEO and grounding; NOARCHIVE keeps pages out of Copilot; data-nosnippet is supported; "artificially engineered language" and prompt injection count as abuse | OFFICIAL (via SEJ summary) | searchenginejournal.com/bing-adds-geo-to-official-guidelines-expands-ai-abuse-definitions/568442 |
| Bing content advice: question H2s, self-contained answers, lists and tables, no key answers only in tabs, PDFs or images | OFFICIAL (Bing staff) | about.ads.microsoft.com/en/blog/post/october-2025/optimizing-your-content-for-inclusion-in-ai-search-answers |
| ChatGPT links carry `utm_source=chatgpt.com` | OFFICIAL | help.openai.com/en/articles/12627856 |

## Studies

| Finding | Evidence | Source |
|---|---|---|
| ChatGPT cites what its own retrieval finds; within a site, only titles and paragraphs that match the questions asked mattered (158k answers) | LARGE | arxiv.org/abs/2610.15033 |
| GEO paper: citing sources, adding quotations and statistics raised visibility in generative answers by up to 30-40 %; keyword stuffing did not | LARGE, peer-reviewed | arxiv.org/abs/2311.09735 |
| AI crawlers fetch JavaScript but do not execute it; Googlebot and Applebot render | LARGE (logs) | vercel.com/blog/the-rise-of-the-ai-crawler |
| Brand web mentions correlate 0.66 with AI Overview visibility, against 0.33 for Domain Rating | LARGE, correlation | ahrefs.com/blog/ai-overview-brand-correlation |
| AI engines favour earned media over brand-owned pages, except for transactional queries | LARGE | arxiv.org/abs/2509.08919; arxiv.org/abs/2601.16858 |
| Only about 38 % of AI Overview citations rank in the top 10 (2026) | LARGE | ahrefs.com/blog/ai-overview-citations-top-10 |
| AI assistants cite fresher content than organic results do | LARGE | ahrefs.com/blog/do-ai-assistants-prefer-to-cite-fresh-content |
| 97 % of llms.txt files got zero requests in a month (137k domains) | LARGE | ahrefs.com/blog/llmstxt-study |
| AI recommendation lists differ in more than 99 % of repeated runs; measure mention rates | LARGE-ish | searchengineland.com/ai-recommendation-lists-rarely-repeat-study-468076 |
| Self-promotional listicles: short-term citations, then a decline (30 % month-on-month) | LARGE/SMALL, vendor | seerinteractive.com/insights/the-listicle-window-is-closing-in-ai-search-30-decline-mom |

## Video reviewed

"Everything I'd Do If I Wanted To Rank #1 on Google in 48 Hours" (Rob Hoffman, 2026-11-04,
youtube.com/watch?v=bIFB538EiVk). Adopted as page-building guidance, labelled OPINION/SMALL:

- choose specific, buying-intent queries you can win;
- compare yourself with the sites that rank now;
- give each page a key-facts summary, 5-8 FAQs, a comparison table, an author block, information gain, a CTA that
  matches intent, and social proof;
- iterate on pages that do not move.

Not adopted as rules:

- "48 hours" and "LinkedIn ranks in an hour" (anecdotes);
- "AI loves tables and summaries" stated as fact;
- FAQs used to add keywords.

Placements on third-party platforms are kept with a site-reputation-abuse caution.

## Tools and skills that informed the design (ideas only, no code copied)

- AgriciDaniel/claude-seo (MIT): fetch the raw page and render only empty JS shells; "do not score what you did not
  measure"; agentic checks.
- mykpono/ultimate-seo-geo (MIT): hidden-instruction scan, FAQ parity, citation sampling, bot-log IP checks.
- seo-skills/seo-audit-skill (MIT): cross-page canonical, sitemap and hreflang rules; "not measured" status.
- zubair-trabzada/geo-seo-claude (MIT): per-passage citability signals.
- coreyhaines31/marketingskills (MIT): skill evaluations.
- Auriti-Labs/geo-optimizer-skill (MIT): preview fixes before applying them; before/after diff.
