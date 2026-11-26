# Step 3: structured data (schema.org JSON-LD)

Structured data tells Google, Bing and AI systems exactly who the business is and what each page offers. It is what
earns product snippets, merchant listings and AI citations. Generate it in the page's language from the same data the
page shows. Templates: `templates/jsonld-*.json`.

| Type | Where | Fields that mattered |
|---|---|---|
| Organization / LocalBusiness | every page | legal name and alternate names in every language, full address, phone, email, company registration number, logo, `sameAs` = official social profiles; `parentOrganization` for a product brand owned by a company |
| WebSite | home page in each language | `name` and `alternateName` (short name, other-language name, domain), which control the site name Google shows |
| BreadcrumbList | inner pages | readable names, not internal ones |
| Product + Offer | product pages **with a visible price** | name, sku, mpn, brand, category (in English in every language), description, image, offers (price, currency, availability, URL) |
| MerchantReturnPolicy (inside Offer) | product pages | country, return window in days, method, who pays return shipping, refund type, link to the terms page, copied from the real terms |
| OfferShippingDetails (inside Offer) | product pages | shipping cost computed the way checkout computes it; deliveryTime with handling and transit days from the owner |
| SoftwareApplication | SaaS home and product pages | name, applicationCategory (e.g. BusinessApplication), operatingSystem "Web", url, description, publisher; offers only if a price is public |
| FAQPage | any page or category with visible questions | built from the questions actually on the page, in its language |
| BlogPosting / Article | blog posts | headline, datePublished, dateModified, author/publisher, image, inLanguage, mainEntityOfPage |

## Rules learned the hard way

- **No visible price means no Product block.** Google rejects a Product without offers, review or aggregateRating;
  hiding prices produced 4 errors. While prices were hidden, only company and breadcrumb data were output.
- **Never invent ratings or reviews.** No `aggregateRating` unless real, visible reviews exist on the page.
- **FAQPage only from visible Q&A.** Generate it from the rendered FAQ block so markup and page can never differ.
- **Brand from part-number rules** when products have no GTIN:
  - Use rules per maker family (e.g. `4098-` → Simplex, `WBB-` → Wheelock), checking each family on maker or
    distributor pages first.
  - Unknown parts get no brand rather than a guess.
  - On the reference site, coverage went to all 228 buyable products.
- **Description fallback:** when no product text was typed, use the page's meta description; 872 products had none.
- **Keep `category` in one language** (English); Google refused an Arabic category path.
- **Two languages:** output the markup in the page's language (names, descriptions, FAQ), with the same IDs and URLs
  for the same entity.
- One Organization entity everywhere, with the same `@id` (e.g. `https://example.com/#organization`), referenced from
  WebSite, Product, BlogPosting and SoftwareApplication.

## Check

- Rich Results Test and validator.schema.org on 2–3 sample pages in each language.
- Search Console → Product snippets, Merchant listings and FAQ, then "Validate fix" for each issue. A validation only
  passes after Google recrawls the examples, which takes 1–2 weeks.
- `audit.py`: no `SCHEMA-*` findings.
