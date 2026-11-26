# Step 1: technical SEO

Aim for one canonical https address per page, a clean robots.txt, a complete sitemap in every language, and the content
present in the HTML. Get this right first: content work is wasted on pages Google cannot reach, reaches twice, or sees
as empty.

## Content must be in the raw HTML (JavaScript sites)

If the audit reports `JS-ONLY-CONTENT`, fix this before anything else.

- Most AI crawlers (GPTBot, ClaudeBot, PerplexityBot, OAI-SearchBot) do not run JavaScript. Google renders it, but later
  and less reliably. A client-rendered single-page app (React/Vue/Angular with an empty `<div id="root">`) is a blank
  page to them.
- Fix: pre-render the public pages at build time (static generation) or render them on the server (SSR). The HTML the
  server sends must already contain the text, title, description, canonical, hreflang, Open Graph and JSON-LD.
  Hydration can add interactivity afterwards. See `platforms.md` for React/Vite and Next.js/Nuxt options.
- Keep logged-in app screens client-rendered, with `noindex`.
- **Check:** `curl -sA "<GPTBot UA>" https://example.com/ | grep -c "<a sentence from the page>"` must be ≥ 1.

## Domain and redirects

- Pick one canonical HTTPS host, such as `https://example.com`. Redirect each alternate host straight to it with a
  permanent status (prefer 301), preserving the requested path and query string. Both HTTP and HTTPS on the
  alternate host must go directly to the canonical HTTPS URL.
- Apply the host redirect before a generic HTTP-to-HTTPS upgrade can send visitors to HTTPS on the alternate host.
  Inspect the actual redirect chain before deciding whether the CDN or the origin needs the fix. See the
  [Cloudflare example](platforms.md#cloudflare-most-common-cdn).
- Map every old-site URL to its closest new page with a 301, not to the home page. Find the old URLs in Bing,
  DuckDuckGo, Search Console and old sitemaps.
- **Behind a proxy or tunnel,** make sure the app knows the public host and scheme, or canonicals, sitemap and hreflang
  come out as `http://` or with the internal host. Example: a Cloudflare tunnel in front of Odoo needed a request
  header rule `X-Forwarded-Host = http.host`.
- **Turn off link-rewriting CDN features for crawlers.** Cloudflare Email Address Obfuscation turned every `mailto:`
  into a `/cdn-cgi/l/email-protection` link that crawlers saw as a 404. On one site that meant 4,472 broken links.
- **Workspace or tenant subdomains** (SaaS: `customer.example.com`) and preview hosts: send
  `X-Robots-Tag: noindex, nofollow` on every host except the main one, and serve `Disallow: /` in their robots.txt.

## robots.txt

Template: `templates/robots.txt`.

- **Rules match by prefix.**
  - `Disallow: /terms` also blocks `/terms-and-conditions`.
  - `Disallow: /shop/address` blocked every product whose URL started with "addressable".
  - End exact paths with `$`, or use a longer path.
  - Test each rule against real URLs; `audit.py` contains a matcher that follows Google's rules.
- **Never block the folders that serve images, CSS and JavaScript.** Put `Allow:` lines before a wider `Disallow:`.
  Google cannot judge a page it cannot render.
- Repeat path rules for language prefixes (`/*/shop/cart`).
- Pages already indexed that should drop out (cart, wishlist, account) need `<meta name="robots" content="noindex">`
  and must **not** be blocked in robots.txt, or Google never sees the noindex. For a fast temporary removal, use
  Search Console → Removals.
- `Content-Signal: search=yes, ai-input=yes, ai-train=yes|no` states the AI policy (the owner chooses ai-train).
- **CDN-managed robots.txt** (Cloudflare "managed robots.txt" / "Block AI bots") can replace or extend yours. Check
  what is actually served.
- If the CDN caches robots.txt, purge it after a change, then ask Search Console to recrawl it (Settings → robots.txt
  report).

## Sitemap

- List every public page, category, product and post, `https://` only, on the main host. Give each a `<lastmod>` with
  the real last change of that page; for products, the later of the product edit and the stock change.
- **List every language.** Some platforms (Odoo, for one) list only the main language: 1,124 English URLs and 0 Arabic.
  After adding the second language the sitemap held 2,248 URLs, and Google's discovered pages rose to match.
- Single-page apps often answer `/sitemap.xml` with the app's `index.html`. Generate a real XML file at build time from
  the same route list as the pre-render.
- Submit it in Search Console and Bing and resubmit after big changes. Clear any server-side sitemap cache after
  changing what it lists (Odoo keeps one for 12 hours).
- Do not list noindex pages, redirects or 404s.

## Canonical and hreflang

- Each page's canonical points to itself, in its own language, on the main https host.
- Each language version lists all versions plus `x-default`, and the links must be reciprocal (A → B and B → A). Ahrefs
  reports "missing reciprocal hreflang".
- **Use ASCII URL slugs in every language.** Arabic-letter category slugs were treated as non-canonical and lost
  hreflang on 170 pages. A fixed English slug for all languages, with 301s from the old addresses, fixed it.
- Use `<html lang="ar" dir="rtl">` / `<html lang="en">`: plain codes, not regional variants like `ar-001`.
- A cross-domain canonical is only for syndicated copies, such as the same article published on two sites. The copy
  points to the original.

## Clean HTML and errors

- One `<html>`, one `<head>` and one `<h1>` per page. Example: a CMS cookie-consent filter wrapped custom head code in a
  second `<html><head>`; the fix was to parse the code as a fragment.
- Return a real 404 status for unknown and removed URLs; a single-page app's catch-all must not answer 200 for
  everything. Do not "Validate fix" in Search Console for URLs that should stay 404.
- **No internal links to redirects.** A hidden price-list switcher linked 2,173 pages to a redirect.
- Hide the platform's info pages (software version, installed apps), test pages, empty blog and jobs pages, and admin
  login pages from visitors and the sitemap.
- Every page needs `<meta name="viewport" content="width=device-width, initial-scale=1">`.

## Check

- Re-run `audit.py`: no critical or high technical findings.
- Test the home page and a real inner page with query parameters for both schemes on the alternate host. Inspect the
  first `Location` and the full chain. There should be one permanent redirect and the destination should keep the
  same path, parameter values and any repeated keys. The canonical HTTPS URL should require zero redirects.

  ```bash
  curl -sS -L --max-redirs 2 -D - -o /dev/null \
    -w 'hops=%{num_redirects} final=%{url_effective}\n' \
    'http://www.example.com/guide?utm_source=seo-audit&check=a%2Bb&check=2'
  ```

- Use Search Console URL Inspection on 2–3 pages ("URL is on Google", the canonical Google selected = yours).
