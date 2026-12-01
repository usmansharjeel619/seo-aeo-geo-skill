# Changelog

## 2.0.0 (2026-12-01)

- One run does everything: every question is asked once (Phase 0), then a non-stop workflow runs to the end with an
  owner to-do list, assumptions log, verification after each fix, before/after compare and a monitoring plan.
- 15 tools behind `scripts/seo.py`: run, audit, crawl, render, speed, content (with competitor gap), schema,
  schema-gen, robots, robots-gen, llms, presence, gsc, citations, logs, indexnow, compare.
- 73 tests against local fixture websites (no internet), including a regression test for each of 33 bugs found in an independent code review; CI on Python 3.9-3.13 (also checked on 3.14).
- Rules updated to December 2026: Search Console generative AI control, search vs training crawlers (23 crawlers incl.
  Meta-WebIndexer, OAI-AdsBot, `__usage_ai-training`), FAQ rich results ended, llms.txt evidence, Bing Copilot
  directives, AI visibility measurement, earned mentions, myths list. Sources in docs/RESEARCH.md.
- `scripts/audit.py` kept as a wrapper for `seo.py audit`; the one-hop path-and-query redirect check from 26 Nov is
  part of the new auditor.

## 1.0.0 (2026-11-26)

- First release: audit script, step-by-step references, templates.
