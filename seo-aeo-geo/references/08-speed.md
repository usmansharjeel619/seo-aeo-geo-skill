# Step 7: speed and Core Web Vitals

Google uses field data from real phones over 28 days at the 75th percentile:

| Metric | Good | Poor |
|---|---|---|
| LCP (largest element shown) | ≤ 2.5 s | > 4 s |
| INP (response to taps and clicks; replaced FID in March 2024) | ≤ 200 ms | > 500 ms |
| CLS (layout shift) | ≤ 0.1 | > 0.25 |

Fix the phone LCP first and judge the results a month later. For INP, cut long JavaScript tasks: defer third-party
scripts, split bundles, and do less work in click handlers.

Tools:
- `seo.py speed URL` gives CrUX field data and PageSpeed with `GOOGLE_API_KEY`.
- `seo.py render URL` gives phone lab LCP, CLS and long tasks without a key. On the reference site, mobile pages rated "poor" fell from 6 to 0.

## Measure first

- **PageSpeed Insights (mobile).** Read the field data (LCP, FCP, CLS, INP, TTFB) separately from the lab score. The lab
  score swings about 10 points between runs, so run it 2–3 times.
- Find the **LCP element** in the report (a hero heading, a background photo or the product photo) and its "load delay"
  and "render delay".
- **Time the server itself** from inside the server (`curl -w '%{time_total}'` against the local port), so the network
  and CDN are separate from the page build time.
- Search Console → Core Web Vitals groups URLs by problem: fix the group, not one URL.
- If the PageSpeed API quota is used up, simulate a phone with Playwright: 4× CPU slowdown, 150 ms RTT, 1.6 Mbps.

## Fixes that worked

| Fix | Effect measured |
|---|---|
| Photos as WebP, max 1,600 px, quality 70; logos as 256-colour PNG at display size | site images 7.6 → 5.9 MB; each logo 116 KB → 12 KB |
| Card/tile images as their own ≤ 512 px WebP q75 copy (the platform made q95 copies) | listing page 1,258 → 566 KB; phone load 9.2 → 5.3 s |
| A smaller hero image for phones via a media-specific preload plus an `@media` rule | hero 116 → 49 KB |
| Load hero slides 2–4 only after the page has loaded | home images about 1.65 → 1.45 MB |
| Image URLs with a content checksum, `Cache-Control: public, max-age=31536000, immutable` | repeat visits load from cache |
| Web fonts through `<link rel="preload">` + onload, with a noscript fallback; minified custom CSS; small consent script inlined | FCP and LCP 2.1 → 1.7 s |
| First image on a page `loading="eager"` + `fetchpriority="high"` (the platform made every image lazy) | the LCP photo starts loading at once |
| `<link rel="preload" as="image" fetchpriority="high">` for a CSS background that is the LCP element | LCP load delay 1.19 → 0.72 s |
| Server: read stock for all products on a page in one query instead of once per product | listing build 0.78 → 0.45 s; queries 307 → 120 |

## JavaScript apps

- Pre-rendering the public pages (`02-technical.md`) removes the blank-until-JavaScript-loads delay. That is usually the
  biggest LCP win.
- Split the marketing pages from the app bundle; serve hashed assets as immutable.

## Often the biggest remaining win

- **Cache the HTML at the CDN for anonymous visitors.** Use a cache rule that bypasses logged-in, cart and checkout
  cookies, plus Early Hints. On the reference site the field TTFB was 1.8 s while the server built most pages in
  0.03–0.45 s. The CDN settings belong to the owner, so prepare the exact rule.
- The platform's own CSS bundle may block rendering. Trim it only if it is safe.

## Check

- PageSpeed on the same 3 pages: compare LCP and the LCP element.
- In 28 days, compare the Search Console Core Web Vitals URL counts.
