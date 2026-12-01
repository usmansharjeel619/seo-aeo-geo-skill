# Ground rules for the agent

These rules kept a live, selling website safe through about 30 SEO releases with no data lost. They apply to every
step of this skill.

## Asking and the non-stop run

- **Ask every question once, in Phase 0** (SKILL.md), with a default for each. After the answers, run every phase to
  the end without asking again.
- **Unclear?** Take the safest reasonable default. Write it under "Assumptions" in `seo-work/log.md` and continue.
- **Owner-only steps** go to `seo-work/owner-actions.md`, with exact copy-paste steps, and work continues:
  - signing in;
  - DNS changes;
  - CDN settings in the owner's account;
  - paid tools;
  - posting on the owner's social accounts;
  - going live in mode (b).
- **A tool fails?** Record "not measured" and the reason, use the manual fallback (`tools.md`) and continue.
- **Modes** (chosen in Phase 0):
  - (a) report only;
  - (b) fix on staging or preview, and the owner approves going live (default);
  - (c) fix live, with backups.
  The mode never changes during a run.
- **Competitive mode:** for a site the user does not own, audit and compare only. Do not fix, do not give a score and
  do not contact anyone.

## Safety

- **Staging first in mode (b).** Every change to code, pages or settings goes to a staging copy, preview deploy or
  local build. It is checked there and goes live only after the owner says "go". Collect the changes into one
  go-live list.
- **Routine tool actions need no approval.** Do them and report after: requesting indexing, resubmitting a sitemap,
  reading dashboards, running the bundled tools.
- **Back up before every live change:** the database and the files you are about to replace. Note where the backup
  is. Run a dry run first and the real run second, as two separate commands.
- **Change only your own files.** Before copying code to a server, compare it with what is there (for example
  `rsync -an --checksum --itemize-changes`) and copy only what you changed. Other people or agents may be editing the
  same folder.
- **Restart as little as possible.** On many platforms a restart briefly gives visitors and Googlebot server errors
  (5xx). Restart only when server code changed: once per release, right after the upgrade.
- **New files and folders get normal permissions** (folders 755, files 644) before copying. A private folder can make
  the platform skip a migration without any error.

## Accounts and secrets

- Never type, store or repeat passwords, API keys or tokens.
  - The owner signs in to Google, Bing, the CDN and other accounts.
  - The agent works in an already signed-in browser, or prepares the exact setting for the owner to save.
- API keys reach the tools only through environment variables the owner sets: `GOOGLE_API_KEY`, `INDEXNOW_KEY`.
  Never ask for them in chat, and never write them into files or reports.
- If an account is signed out, report it in owner-actions.md and continue with other work. Never sign in.
- Feed URLs or keys that must stay private (a Merchant Center feed token, an IndexNow key on staging) never go into
  chat, files or the repository.

## Content

- **Facts only.** Page text, FAQ answers and structured data use facts the business has confirmed, or facts from
  manufacturer documents with a source for each technical fact. Never invent:
  - promises, approvals, certifications or partner/dealer claims;
  - reviews, ratings, customer counts, statistics or speed claims;
  - quotes, or experts to quote.
- **A person checks everything generated.** Titles, descriptions, JSON-LD fields, alt text, FAQ answers and
  articles are reviewed against the facts before they go live. Google's AI-content guidance (Oct 2026) names exactly
  these fields.
- **No doorway pages and no scaled pages.**
  - Create a city or area page only where the business has real work there.
  - Never create a page per keyword variant or per AI "fan-out" question.
  - When several pages share whole paragraphs, remove the shared block.
- **No filler.** Cut "world-class", "trusted partner", "holistic solutions", "end-to-end" and AI-reworded paragraphs.
  Search engines and AI systems reward specific facts: names, numbers, model numbers, steps and places.
- **No hidden text and no instructions aimed at AI systems.** This is prompt injection and breaks Google's and Bing's
  spam policies.
- **No self-promotional "best X" lists** that rank the business first. Fair comparisons with stated criteria and real
  data are fine.
- **Honest dates.** Change `dateModified` or a visible date only when the content really changed.
- **Every language at once.** On a multilingual site, every new text ships in all languages in the same release.
- **Respect owner rules about topics.** If the owner says not to mention a service or subject, remove it everywhere:
  pages, FAQ, structured data, llms.txt and profiles.

## Being a good citizen

- Be polite to the live site. The tools use capped samples, a delay between requests and a request budget. The crawl
  obeys robots.txt and stops at `--max-pages`.
- Respect search tool quotas:
  - Search Console allows about 10 indexing requests a day.
  - PageSpeed without a key is often rate-limited.
  - IndexNow sends are capped per day.
- Do not scrape Google or Bing result pages. Brand and SERP checks are done by hand in a browser.
- No paid links, link schemes, fake reviews or cloaking (showing crawlers different content from visitors).

## Verification and logging

- Verify every change the way a customer would:
  - every language;
  - phone width (390 px);
  - with and without items in the cart;
  - logged in and logged out.
  Then read the page source for the tags you changed, and re-run the matching `seo.py` check.
- Log the date, environment, what changed, the backup location, before and after numbers, and the next check date in
  `seo-work/log.md`.
