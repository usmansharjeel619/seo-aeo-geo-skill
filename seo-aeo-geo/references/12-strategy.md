# Strategy: which queries to win, with which page, where

Technical fixes make a site eligible. Strategy decides what it can win. Do this in Phase 2, then build the content in
Phase 3, step 5.

## 1. Collect the queries (real data first)

1. **Search Console export:**
   - `seo.py gsc Queries.csv --brand <brand>` lists:
     - striking-distance queries (positions 4-20 with real impressions): the fastest wins;
     - CTR gaps (rank fine, clicked rarely): fix the title and description;
     - question queries: FAQ and section headings;
     - brand share.
   - A query+page export also shows cannibalisation (two pages competing for one query).
2. **Buyer language:** sales e-mails, quote requests, calls and chat logs (Phase 0, question 5).
3. **Seeds × modifiers:** for each product or service and each competitor brand, combine the seed with:
   - "price" / "cost";
   - "best … for <use>";
   - "vs";
   - "alternatives";
   - "near me" / "<city>";
   - "how to choose";
   - "compatible with";
   - "spare parts".
   Check volumes with any keyword tool the owner has (Ahrefs, Semrush, Google Ads Keyword Planner) or with Search
   Console impressions. Never scrape Google.
4. **AI prompts:** the same questions in conversational form feed the AI panel (`10-monitoring.md`).

## 2. Score each query

| Factor | Look at |
|---|---|
| Intent | Buying (price, buy, vs, alternatives, best X for Y) earns money sooner than learning queries |
| Specific > broad | "fire alarm panel price riyadh" beats "fire alarm"; long, specific queries convert better and are easier to win |
| Winnable | Look at who ranks now. If every page in the top 10 is a far stronger site (third-party DR/DA is a rough proxy; Google does not use it), aim for a more specific query or another surface. If weak or off-topic pages rank, your own page can win |
| What the answer looks like | Open the results and an AI answer (by hand). Are they product pages, guides, videos, forum threads or comparison tables? Build that format |
| Your advantage | Do you have something unique for it: stock, price, local presence, project references, expertise? |

Keep a short table in `seo-work/plan.md` with: query → intent → target page (existing or new) → format → unique
material → status.

## 3. One page per topic, not per keyword

- Map each query group to **one** page. Variants and follow-up questions become sections, FAQ entries or table rows on
  that page.
- Merge or redirect pages that compete for the same query; the cannibalisation list in `gsc` shows them.
- Write a new page only for a real topic, product family, city with real work, or comparison that has demand.

## 4. Build the better page

Run `seo.py content <our page> --competitors <3-5 pages that rank>`. The gap list shows what most ranking pages have
and ours lacks: question headings, a table, video, author, statistics, length, schema types. Then add:

- the answer first, the follow-up questions, and a table for comparisons;
- **information gain**: your own numbers, photos, project references or expert comment;
- an author or company block, and honest dates;
- a call to action that matches the intent (`03-on-page.md`).

Do not copy competitor text, and do not add sections that do not fit the buyer just to match a count.

## 5. Where to publish

- **Your own site first:** it is what you control and what converts.
- **Strong results pages:** when the results are dominated by strong sites, also publish where AI and Google already
  look:
  - a YouTube explainer, embedded on your page;
  - an original article on the company's LinkedIn page that links back;
  - an accurate listing on the comparison or directory sites that get cited.
  These are owner actions; the agent drafts the texts.
- **Avoid "parasite" placements:** paid or rented articles on unrelated strong sites. Google's site-reputation-abuse
  policy targets them, and the gains are temporary.

## 6. Iterate

- After 2-4 weeks, check positions and AI-panel rates for each target query.
- If a page is not moving, compare it again with what ranks (`content --competitors`), add what is missing, and
  improve the live page rather than publishing many thin pages.
- Re-run `gsc` monthly. New striking-distance queries are the next work list.
