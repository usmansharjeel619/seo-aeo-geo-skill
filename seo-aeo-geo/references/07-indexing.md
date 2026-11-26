# Step 6: getting indexed

Submit the sitemap to Google and Bing, request indexing for the pages that matter, and announce every change through
IndexNow. The reference site went from launch to 2,180 indexed pages in 4 weeks.

## Google Search Console

- Use a **Domain property**, which covers http, https, www and every path. It is verified by a DNS TXT record that the
  owner adds.
- Submit `https://example.com/sitemap.xml`. Check that "Discovered pages" equals your URL count, and resubmit after
  adding pages or languages.
- **URL inspection → Request indexing** for new or changed key pages: home, main service pages, new landing pages and
  articles, best sellers, and pages whose title or content changed. The quota is about 10 a day (rolling 24 hours), so
  prioritise and spread requests over days.
- After a robots.txt fix, open Settings → robots.txt report and request a recrawl.
- Read the page indexing reasons and act only on real problems. These are normal:
  - "Alternate page with proper canonical tag" (filter and sort variants, syndicated copies)
  - "Excluded by noindex" (cart, paging)
  - "Page with redirect" (old addresses)
  - "Not found (404)" (removed URLs)

## Bing Webmaster Tools

- Add the site; importing from Search Console is fastest. Submit the sitemap.
- Submit the main pages in every language, plus any old-site URLs Bing still shows, so it sees the 301s. On the
  reference site that was 74 URLs on day one.
- Read the SEO recommendations, but verify each against the live page; several came from a stale scan of the old site.

## IndexNow (Bing, Yandex, Seznam, Naver and others)

- Serve a key file (e.g. `/<key>.txt` or a configured path) containing the key as plain text.
- Run a daily server job, or on a static site a deploy step, that sends the URLs changed since the last run to
  `https://api.indexnow.org/indexnow`. Include pages by edit date and products by edit or stock change, in every
  language.
- **Cap it** at, say, 200 a day: changed pages first, then products by a stored cursor. Bing flagged "Avoid IndexNow
  batch mode" after 912 URLs went at once following a bulk data update.
- The first submission can return 403 "SiteVerificationNotCompleted" until the key file has been fetched; retry after a
  few minutes.
- Keep it **off on staging and preview builds**, with a setting that is on only in production, so test sites never
  announce URLs.
- After a bulk content change that the daily job does not cover, announce those URLs once by hand, in every language.

## Check

- Search Console: indexed count rising; sitemap "Discovered" matches.
- Bing: the sitemap was read, and the URLs you submitted show as indexed.
- IndexNow log: 200/202 responses, no errors.
