# Platform notes

How to recognise the platform:

- `<meta name="generator">`
- response headers (`x-powered-by`, `server`, `x-shopify-stage`)
- asset paths (`/wp-content/`, `/web/assets/`, `/_next/`, `/assets/index-<hash>.js`)
- cookie names

## Odoo (website / eCommerce)

- Pages are QWeb views (`ir.ui.view`, arch translated per language in `arch_db` jsonb). Write all languages in one SQL
  update of `arch_db`; ORM writes in one language can rewrite the other language's terms.
- SEO fields: `website_meta_title`, `website_meta_description` and `website_meta_og_img` on pages, products, categories
  and blog posts. Set them in bulk from `odoo shell` with a dry-run flag.
- **Sitemap:** Odoo lists only the main language and gives products no lastmod. Override the website's sitemap
  enumeration in a custom module to add every language and real dates. Odoo caches the sitemap for 12 hours, so delete
  the cached attachment after a change.
- **Behind a proxy or tunnel,** set `proxy_mode = True` and pass `X-Forwarded-Host` / `X-Forwarded-Proto`, or links
  come out as `http://`.
- **JSON-LD:**
  - Odoo's default product markup can expose hidden prices or internal names; replace it in a custom module with markup
  built from what the page shows.
  - FAQPage can be generated server-side from the visible FAQ blocks.
- `/website/info` reveals the version and apps, so make it 404 for visitors.
- Empty blogs, jobs and events pages: unpublish them and keep them out of the sitemap.
- Arabic category slugs come from Arabic names. Force ASCII slugs and add 301s.
- Restart after a module upgrade (`-u`) before serving pages; after a Python change only, a restart is enough.
- Cloudflare Turnstile (`website_cf_turnstile`) also protects the staff login once the secret key is set. Save the site
  key and the secret together.

## WordPress

- Use one SEO plugin (Yoast, Rank Math or SEOPress) for titles, descriptions, canonical, sitemap and basic schema.
  Disable the others.
- Multilingual: WPML or Polylang with hreflang; check that the sitemap includes every language.
- Remove `?replytocom` and attachment pages (redirect to the parent) and thin tag archives (noindex).
- Speed: a caching plugin plus a CDN, WebP images, fewer plugins.

## Shopify

- Titles and descriptions in the "Search engine listing" of each product or collection. Bulk edit via CSV or the Admin
  API.
- The theme's `product.json` / `theme.liquid` hold the default JSON-LD. Check that Product has offers and avoid
  duplicate Product blocks from apps.
- `robots.txt.liquid` customises robots.txt. The sitemap is automatic, per market and language when Markets are on.
- Collection filter URLs: canonical to the collection, not indexed.

## React / Vite / Vue / Angular single-page apps

- The default build ships an empty `<div id="root">` and an nginx `try_files … /index.html` fallback. The result:
  - no text for AI crawlers;
  - every URL answers 200 (soft 404s);
  - `/sitemap.xml` and `/robots.txt` return HTML unless the files exist.
- **Fix the public pages with one of these:**
  - pre-rendering at build time: `vite-plugin-prerender` / `vite-ssg`, `react-snap`, or a small script that renders
    each route with `renderToString`;
  - a separate static marketing site (Astro, Eleventy, Hugo) on the main domain, with the app on `/app` or a
    subdomain;
  - moving the public pages to an SSR framework (Next.js, Nuxt, Remix).
- **Head tags per route** in the pre-rendered HTML: react-helmet-async, `@unhead`, or the SSR framework's metadata API.
- **nginx:** serve real files first; send only known app routes to `index.html`; anything else gets a real 404 page:
  ```nginx
  location = /robots.txt  { try_files /robots.txt =404; }
  location = /sitemap.xml { try_files /sitemap.xml =404; }
  location = /llms.txt    { default_type text/plain; try_files /llms.txt =404; }
  location /app/          { try_files $uri /index.html; }     # client-rendered app
  location /              { try_files $uri $uri/index.html $uri.html =404; }  # pre-rendered pages
  error_page 404 /404.html;
  ```
- **Multi-tenant SaaS on subdomains:** `map $host $robots_tag { default "noindex, nofollow"; example.com ""; }` then
  `add_header X-Robots-Tag $robots_tag always;`, and a robots.txt per host (tenants: `Disallow: /`).

## Next.js / Nuxt / Remix / SvelteKit

- Use SSR or static generation for public pages. Next.js has the `metadata` API, plus `app/sitemap.ts`,
  `app/robots.ts` and the `alternates.languages` hreflang setting.
- JSON-LD: render `<script type="application/ld+json">` in the page component (server side).
- Watch for client-only components that hide the main text behind `useEffect`.

## Static sites (Hugo, Astro, Eleventy, Jekyll)

- Usually fine for crawlers. Check the sitemap plugin, hreflang for i18n, the 404 page status, and image sizes.

## Cloudflare (most common CDN)

These settings are in the owner's account, so prepare the exact setting.

- For a proxied `www` alias, a [Single Redirect](https://developers.cloudflare.com/fundamentals/manage-domains/redirect-domain/)
  can match `http.host eq "www.example.com"` and target `concat("https://example.com", http.request.uri.path)`.
  Use 301 and enable **Preserve query string**. Verify that the rule handles HTTP and HTTPS before forwarding to the
  origin. If it still takes two hops, identify which layer issues the first redirect and fix its rule order.
- AI crawlers: the managed robots.txt and the "Block AI bots" / AI Crawl Control setting override or extend your
  robots.txt.
- Turn Email Address Obfuscation off; it rewrites mailto links into 404s for crawlers.
- Caching: cache rules for static assets. For HTML caching of anonymous visitors, bypass on session, cart and checkout
  cookies. Purge robots.txt and sitemap after changes.
- A request header rule like `X-Forwarded-Host = http.host` may be needed behind a tunnel.
