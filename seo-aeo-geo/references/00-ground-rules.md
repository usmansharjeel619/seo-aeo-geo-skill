# Ground rules for the agent

These rules kept a live, selling website safe through about 30 SEO releases with no data lost. They apply to every
step of this skill.

## Safety

- **Staging first.** Every change to code, pages or settings goes to a staging copy, preview deploy or local build, is
  checked there, and goes live only after the owner says "go". Routine tool actions need no approval; do them and
  report after. Examples: requesting indexing, resubmitting a sitemap, reading dashboards.
- **Back up before every live change**: the database and the files you are about to replace. Note where the backup is.
  Run a dry run first and the real run second, as two separate commands.
- **Change only your own files.** Before copying code to a server, compare it with what is there (for example
  `rsync -an --checksum --itemize-changes`) and copy only what you changed. Other people or agents may be editing the
  same folder.
- **Restart as little as possible.** On many platforms a restart briefly gives visitors and Googlebot server errors
  (5xx). Restart only when server code changed, once per release, right after the upgrade.
- **New files and folders get normal permissions** (folders 755, files 644) before copying. A private folder can make
  the platform skip a migration without any error.

## Accounts and secrets

- Never type, store or repeat passwords, API keys or tokens. The owner signs in to Google, Bing, the CDN and other
  accounts. The agent works in an already signed-in browser or prepares the exact setting for the owner to save.
- If an account is signed out, report it and stop; never sign in.
- Feed URLs or keys that must stay private (a Merchant Center feed token, an IndexNow key on staging) never go into
  chat, files or the repository.

## Content

- **Facts only.** Page text, FAQ answers and structured data use facts the business has confirmed or that come from
  manufacturer documents, with a source for each technical fact. Never invent:
  - promises, approvals, certifications or partner/dealer claims
  - reviews, ratings, customer counts or speed claims
- **No doorway pages.** Create a city or area page only where the business has real work there. Do not mass-produce
  near-identical pages; when several pages share whole paragraphs, remove the shared block.
- **No filler.** Cut "world-class", "trusted partner", "holistic solutions", "end-to-end" and AI-reworded paragraphs.
  Search engines and AI systems reward specific facts: names, numbers, model numbers, steps, places.
- **Every language at once.** On a multilingual site, every new text ships in all languages in the same release.
- **Respect owner rules about topics.** If the owner says not to mention a service or subject, remove it everywhere:
  pages, FAQ, structured data, llms.txt and profiles.

## Being a good citizen

- Be polite to the live site: capped samples, a delay between requests, no full crawls from scripts (read the sitemap
  instead).
- Respect search tool quotas. Search Console allows about 10 indexing requests a day, and the PageSpeed API has a small
  daily quota.
- No paid links, link schemes, fake reviews or cloaking (showing crawlers different content from visitors).

## Verification and logging

- Verify every change the way a customer would: every language, phone width (390 px), with and without items in the
  cart, logged in and logged out. Then read the page source for the tags you changed.
- Log the date, environment, what changed, the backup location, before and after numbers, and the next check date. A
  status file plus a task tracker works well.
