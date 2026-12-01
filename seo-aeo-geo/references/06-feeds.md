# Step 5: product feed and Google merchant listings (shops only)

There are two routes into Google Shopping:

- **Free merchant listings** come from product page markup (step 3) and need no account.
- **The Shopping tab and Merchant Center** need a feed and a Merchant Center account that the owner creates.

Do the markup first; on the reference site it gave 15 valid merchant listings before any feed existed.

## Fix the Merchant listings report first

Search Console → Shopping → Merchant listings. The issues met, in order:

1. missing brand or GTIN
2. hasMerchantReturnPolicy
3. shippingDetails
4. invalid category on other-language pages
5. missing description
6. missing deliveryTime

Fix each in the markup, then press "Validate fix" for each issue.

## Build the feed

Example: `/gmc.xml`, RSS 2.0 with the `g:` namespace, built with the same rules as the markup.

- **Include only products a visitor can buy online right now:** a real price, in stock, and orders open. Google
  requires a buy option on the landing page.
- **Fields:**
  - `g:id`, `g:title`, `g:description`
  - `g:link`: the canonical product URL, without a language-redirect prefix
  - `g:image_link`
  - `g:price` with currency
  - `g:availability`
  - `g:brand`, from the same part-number brand rules
  - `g:mpn`, `g:condition`
- **Shipping:** `g:shipping` per item is the same one-piece delivery charge that the product page and checkout show.
- **Protect the feed URL** with a secret token that only Merchant Center knows. The token never goes into chat, files
  or the repository.

## Owner steps

1. Create the Merchant Center account.
2. Verify and claim the domain.
3. Add the feed URL.
4. Set shipping and returns to match the site.

Search Console shows "Display your N products on the Shopping tab" once the markup is valid; that is the prompt to do
it.

## Check

After the first fetch, read the Merchant Center diagnostics: item counts against the feed, and price or stock
mismatches.

## Other feeds and rules (2026)

- **ChatGPT shopping:** OpenAI accepts merchant product feeds through the Agentic Commerce Protocol; the owner applies
  at chatgpt.com/merchants. Do this after Merchant Center works. It is optional.
- **AI-generated images** in Merchant Center need IPTC `TrainedAlgorithmicMedia` metadata, and AI-written titles and
  descriptions need their own label.
- Keep Merchant Center and Business Profile data current. Google's AI features use them directly.
