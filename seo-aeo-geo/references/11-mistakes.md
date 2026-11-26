# Mistakes and lessons learned

Each of these cost a day or more on a real site. Check for them up front.

| Mistake | What happened | Lesson |
|---|---|---|
| robots.txt prefix rules | `Disallow: /terms` blocked the terms page; `Disallow: /shop/address` blocked 176 "Addressable" products; `Disallow: /web/` blocked every image and stylesheet | Test each rule against real URLs; end exact paths with `$`; allow asset folders |
| CDN-managed robots.txt | Cloudflare's managed robots.txt blocked AI crawlers on one zone without anyone editing the file | Check what is actually served, not just your file |
| JavaScript-only public pages | A single-page app served an empty `<div id="root">`: AI crawlers saw a blank site, every URL answered 200 and `/sitemap.xml` returned HTML | Pre-render public pages; real 404s; a real XML sitemap |
| Removing prices from markup | Product markup without offers was rejected (4 errors) | Output Product only when a price is shown |
| Upgrade without an immediate restart | Pages served new templates with old server code: a few 500 errors, one to Googlebot | Restart right after the upgrade, before running any page script |
| New folder created with private permissions | The server skipped a migration without an error | Set new folders to 755 and files to 644 before copying |
| Saving one language through the CMS editor | Arabic words appeared on the English page | Write all languages in one database update |
| Part numbers in Arabic text | "4098-9714" displayed as "9714-4098" | Wrap codes in `<span dir="ltr">`; LRM in titles |
| Stale product text | "In stock" shown on 801 products with no stock | Build stock and delivery wording from live data |
| CDN e-mail obfuscation | 4,472 links to 404 addresses in the crawl and 585 404s in Search Console | Turn off link-rewriting features |
| IndexNow bulk send | 912 URLs at once after a data update; Bing warning | Daily cap and cursor |
| Non-ASCII URL slugs | No hreflang on 170 Arabic pages | ASCII slugs in every language |
| Sitemap in the main language only | 0 Arabic pages listed; some not crawled for 3 weeks | List every language with its own URL |
| "Validate fix" on addresses that should be 404 | The validation can only fail | Leave true 404s alone; Google drops them |
| Ad hoc crawl from a script | A count script fetched site pages one by one for 2 minutes | Read the sitemap file only; never crawl the live site from a script |
| Search Console quota | About 10 indexing requests a day; the rest refused | Prioritise and spread requests over days |
| Proxy without host headers | Sitemap, canonicals and hreflang came out as `http://` | Pass the public host and scheme to the app |
| Duplicate business listing | A new Business Profile became a "Duplicate" of an old one with a wrong address | Search for existing listings first |
| Unconfirmed facts | Three different office numbers across website, partner list and Maps | One confirmed set of company facts, everywhere |
