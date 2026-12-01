# Step 8: off-site (local listing, profiles, links)

For AI answers this is the biggest lever after the site itself:

- Brand mentions on other sites correlate with AI Overview visibility about twice as strongly as Domain Rating
  (Ahrefs, 75k brands).
- AI engines cite earned media (independent reviews, press, comparison sites, associations, YouTube) far more than
  brand-owned pages.

Off-site work is mostly the owner's, because it needs their accounts and relationships. The agent prepares exact texts
and checks the results. Once the site itself is clean, this becomes the main limit. For example, Bing reports "not
enough inbound links from high quality domains".

## Google Business Profile (local businesses)

- Keep one listing only, with the exact address, map pin, phone, website, hours, categories and photos. Verify it;
  video verification is faster than a postcard.
- **Search for an existing listing before creating one.** On the reference site one already existed with a wrong
  address and a pending postcard, and the new one became a "Duplicate".
- With a Google Workspace account, the Workspace admin must turn on the "Search and Assistant" service, or Business
  Profile answers "Service not allowed".

## Reviews

Ask real customers for Google reviews after delivery. Never buy or write reviews.

## Company profiles and citations

- **LinkedIn company page:** name, tagline in every language, website, founded year, address.
- **Maker "find a partner" listings, industry associations and local directories:** the same name, address and phone as
  the website, character for character.
- **For a product brand owned by a company:** a showcase page, or a mention on the company page, linking to the product
  site.

## Links

- Earn links from:
  - supplier and partner pages
  - project owners and contractors
  - industry news
  - guides others will cite (comparison guides, buying checklists, original data)
- Search Console → Links shows progress; on the reference site external links went from 27 to 70 in the first two
  weeks.
- Never use paid links, link exchanges or private blog networks.
- **Cross-links between your own sites** (a company site and a product site) are fine and useful when they help the
  visitor. Keep them relevant and use canonical links for any shared articles.

## Email trust (optional)

- Add SPF and DMARC records for the domain, so site and order emails are not marked as spam. For example:
  - `v=spf1 include:_spf.google.com ~all`
  - `v=DMARC1; p=none`
- DKIM is set up in the mail provider's admin console.
- These are DNS changes, so the owner decides.

## Earned mentions for AI answers

Ask "where does AI already look for our topic?" Run the AI panel (`10-monitoring.md`), note the `cited_urls`, and
`seo.py citations score` lists the most-cited domains. Then aim to be described accurately there:

- **Trade press and associations:** project news, original data, expert comment with a named person.
- **Comparison and review sites in the niche:** a complete, accurate listing.
- **Supplier, maker and partner pages:** listings that link back.
- **YouTube:** short explainers on the key buyer questions. YouTube is one of the most-cited sources in AI Overviews.
  Use a title that matches the question, a visible presenter, a real description, and embed the video on the matching
  site page.
- **LinkedIn articles on the company page.** These can rank and be cited quickly. Write each as an original piece,
  not a copy of the site page, and link to it.
  - Caution: publishing mainly to borrow another site's authority is a grey zone under Google's site-reputation-abuse
    policy.
  - Keep it genuine company content.
- **Reddit and industry forums:** genuine answers from a named staff account only. Never astroturf.
- **Wikidata or Wikipedia,** only if the business is notable with independent sources. `seo.py presence` shows
  whether an entity exists and links the website.
- **Common Crawl:** `presence` shows how many pages are in the open crawl many models train on. A site with few
  captures needs links from sites the crawl visits often.

Inauthentic or seeded mentions do not help and break policies.
