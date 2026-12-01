# Step 2: on-page SEO

Every page gets a keyword title, a factual description, one clear H1, internal links, and the same in every language.
Write in the words buyers actually search, taken from Search Console queries, not guesses.

## Titles and descriptions

- **Title:** main keyword + place (if local) + brand, at most 70 characters; Bing flags longer ones. Example: "Fire
  Alarm & LPG Contractor in Saudi Arabia | Brand" (66). If a title is too long, drop the " | Brand" suffix on that page
  rather than cutting words.
- **Description:** 120–160 characters, full sentences, no mid-word cut. State what the page offers and the next action
  (order, request a quote, register).
- **Keep generated text true to the live state.** A stored description said "in stock" on all products while 801 of
  1,038 had no stock. Build it per page from live data:
  - in stock: "… in stock in <city>. Order online with delivery in <country> or request a quote."
  - not in stock: "… supplied to order. Request a quote …"
  - Text typed by staff always wins.
- **Generate in bulk with a script:** dry run first, idempotent, never overwriting text a person typed. Cover every
  product, category, shop and page, in every language.

## Page building blocks that win (check with `seo.py content URL --competitors …`)

Compare your page with the 3-5 pages that rank for its query. Add what they have and you lack, as long as it fits the
buyer and uses real facts.

- **Answer first:** 1-3 sentences under the H1, or a short "key facts" list of about 5 bullets that answers the main
  question.
- **Question headings:** 4-8 real buyer questions as H2/H3, each answered in 2-3 sentences (40-60 words) that make sense
  on their own. Use the words buyers use (Search Console queries), not keyword stuffing.
- **Comparison table** on pages that compare models, options or prices, as a real HTML `<table>` with header cells, not
  an image.
- **Author block** on articles and guides: name, role, photo, a short line on experience, and a link to the profile
  (LinkedIn), plus `author` in the markup.
- **Information gain:** at least one thing the other pages do not have, such as your own prices and lead times,
  project references, test results, original photos or a named expert's comment.
- **A clear call to action that matches intent.**
  - Buying queries (price, buy, "X vs Y", "alternatives") → buy, quote or book.
  - Learning queries → a guide or a download, with a softer next step.
  - Repeat the action after the key sections. Keep sticky bars small on phones so they do not cover content or
    shift the layout.
- **Social proof:** named projects, customers or results with numbers, linked to case pages. Use only real ones.
- **Video** where it explains better: embed your own YouTube explainer on the page.

## Headings and page text

- One H1 that contains the main phrase. If people search a word the page never uses, add it: every "IoT" search went
  to an old page because the new page never said "IoT".
- **Landing pages only where the business is real:**
  - city pages only for cities with real work
  - model or family pages for the main product lines
  - comparison guides that answer common buying questions ("model A vs B vs C")
- **No near-duplicates.** When four city pages shared 10 identical sentences (52–64 % alike), the shared block was
  removed from three of them.
- Remove filler phrases. Specific facts (names, numbers, model numbers, project names, delivery terms) rank and get
  cited.

## Cover the next questions on the same page

AI engines and Google expand a query into related sub-questions ("query fan-out"). Answer the obvious next questions
(cost, time, compatibility, alternatives, how to choose) in sections of the same page. Never create a separate thin
page per variant: Google treats that as scaled content abuse.

## Guides for weak searches

1. Find queries at positions 10–30 with real impressions in Search Console.
2. Find the page Google shows for each.
3. On that page, add:
   - a better title and description;
   - a short intro above the list or products;
   - a guide below it: a heading, facts, links, and 3 questions with answers (FAQPage markup, step 3).

On the reference site this was done for 7 shop categories in two rounds.

## Product and service detail pages

- Use real details from manufacturer datasheets: summary, specifications, "works with", approvals/listings, and the
  datasheet, certificate and manual as downloads. Pull facts with a quote from the source for each, check them, and
  write them in every language. Never invent a specification.
- Every page needs a clear action: buy, request a quote, or register, with stock and delivery shown where relevant.
- Use real photos with alt text; decorative images keep `alt=""`.

## Internal links

- Add a "Related pages" block to each landing page (other cities, product families, guides, shop or sign-up).
- Link each detail page to its family page; for parts, a part-number rule works (e.g. `4100-` → the 4100 family page).
- On the reference site, in-content links to the city pages went from 1 to 13–19 each, and to the model pages from 2 to
  16–30.
- Never link a page to itself, and never link to an address that redirects.

## Blog and articles

- Write articles that answer real questions buyers ask, using facts from your own data or manufacturer documents. Link
  each article to 5–10 relevant product or service pages.
- **Same article on two sites** (e.g. a company site and a product site): publish the original on one; the other copy
  carries `<link rel="canonical" href="<original URL>">`. Until the original exists, the copy is self-canonical and is
  switched later.
- Use BlogPosting markup (step 3) and list every post in the sitemap.

## Second language (e.g. Arabic)

- Translate every page, menu, title, description, FAQ and label, using a fixed glossary for brand and technical terms.
  Keep part and model numbers unchanged.
- Arabic needs:
  - a right-to-left layout, an Arabic web font, no letter-spacing, and mirrored icons and lists;
  - a visible language switch on every page.
- **Bidirectional text:**
  - A part number after Arabic words displays reversed ("4098-9714" shows as "9714-4098").
  - Temperatures break too ("38°C" shows as "C°38").
  - Fix: wrap each code and temperature in `<span dir="ltr" style="white-space:nowrap">`. In titles, which cannot hold
    HTML, put a left-to-right mark (U+200E) before the code.
- **Write all languages of a page in one database update.** On Odoo, saving one language through the editor pushed
  changed Arabic words into the English page.
- After every content change, check with a script that 0 terms are left untranslated.

## Check

- Re-run `audit.py`: no missing, long or duplicate titles and descriptions; exactly one H1 per page.
- Read 3 pages in each language at phone width.
