"""robots.txt parsing and matching that follows Google's documented rules (RFC 9309).

- A crawler obeys the group(s) with the most specific matching user-agent token; otherwise the `*` group.
- Within the chosen rules, the longest matching path wins; on a tie, Allow wins.
- `*` matches any sequence, `$` anchors the end. Matching is on the path plus query.
"""
import re
import urllib.parse

# name, robots.txt token, live-test user agent (None = robots.txt control token only), purpose
CRAWLERS = [
    ("Googlebot", "googlebot", "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "search"),
    ("Bingbot", "bingbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm) Chrome/131.0 Safari/537.36", "search"),
    ("Google-Extended", "google-extended", None, "ai-train-control"),
    ("Applebot", "applebot", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)", "search"),
    ("Applebot-Extended", "applebot-extended", None, "ai-train-control"),
    ("OAI-SearchBot", "oai-searchbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.3; +https://openai.com/searchbot", "ai-search"),
    ("ChatGPT-User", "chatgpt-user", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot", "ai-user"),
    ("GPTBot", "gptbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.3; +https://openai.com/gptbot", "ai-train"),
    ("Claude-SearchBot", "claude-searchbot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-SearchBot/1.0; +Claude-SearchBot@anthropic.com)", "ai-search"),
    ("Claude-User", "claude-user", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)", "ai-user"),
    ("ClaudeBot", "claudebot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)", "ai-train"),
    ("PerplexityBot", "perplexitybot", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)", "ai-search"),
    ("Perplexity-User", "perplexity-user", "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)", "ai-user"),
    ("DuckAssistBot", "duckassistbot", "DuckAssistBot/1.2; (+http://duckduckgo.com/duckassistbot.html)", "ai-search"),
    ("Meta-ExternalAgent", "meta-externalagent", "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)", "ai-train"),
    ("Meta-WebIndexer", "meta-webindexer", "Meta-WebIndexer/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/web-crawlers)", "ai-search"),
    ("Meta-ExternalFetcher", "meta-externalfetcher", None, "ai-user"),
    ("OAI-AdsBot", "oai-adsbot", None, "ads"),
    ("GoogleOther", "googleother", None, "other"),
    ("Bytespider", "bytespider", None, "ai-train"),
    ("CCBot", "ccbot", "CCBot/2.0 (https://commoncrawl.org/faq/)", "ai-train"),
]
PURPOSE_TEXT = {
    "search": "search index (also feeds Google AI Overviews / AI Mode and Bing Copilot)",
    "ai-search": "AI search answers and citations",
    "ai-user": "fetches a page when a user asks the assistant",
    "ai-train": "model training",
    "ai-train-control": "robots.txt token only: controls AI training/grounding use, not crawling",
    "ads": "checks ad landing pages",
    "other": "research and one-off crawls",
}
# Since 2026 several vendors honour a cross-vendor training opt-out group. `User-agent: *` does NOT match it.
TRAINING_OPTOUT_TOKEN = "__usage_ai-training"


def _agent_token(value):
    """RFC 9309: the product token is the leading [a-zA-Z_-] characters ('Googlebot/2.1' -> 'googlebot')."""
    m = re.match(r"[a-z_*-]+", value.strip().lower())
    return m.group(0) if m else ""


def _norm_path(path):
    """Normalise percent-encoding (RFC 9309 2.2.2): encode non-ASCII as UTF-8, upper-case existing escapes."""
    path = urllib.parse.quote(path, safe="/%:@!$&'()*+,;=~-._?*$")
    return re.sub(r"%[0-9a-fA-F]{2}", lambda m: m.group(0).upper(), path)


def parse(text):
    groups, sitemaps, signals, other = [], [], [], []
    agents, rules, in_agents = [], [], False
    text = (text or "").lstrip("\ufeff")
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = (s.strip() for s in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            token = _agent_token(val)
            if not in_agents and (agents or rules):
                groups.append((agents, rules))
                agents, rules = [], []
            if token:  # an empty User-agent line names nobody
                agents.append(token)
            in_agents = True
        elif key in ("allow", "disallow"):
            rules.append((key == "allow", val))
            in_agents = False
        elif key == "sitemap":
            sitemaps.append(val)
        elif key == "content-signal":
            signals.append({"agents": list(agents), "value": val})
            in_agents = False
        else:
            other.append((key, val))
            if key == "crawl-delay":
                in_agents = False
    if agents:
        groups.append((agents, rules))
    return {"groups": groups, "sitemaps": sitemaps, "signals": signals, "other": other}


def _rule_regex(pattern):
    rx = "^" + re.escape(pattern).replace(r"\*", ".*")
    if rx.endswith(r"\$"):
        rx = rx[:-2] + "$"
    return re.compile(rx)


def names_group(robots, token):
    token = token.lower()
    return any(a != "*" and token == a for agents, _ in robots["groups"] for a in agents)


def rules_for(robots, token):
    token = token.lower()
    # Apple: when robots.txt does not name Applebot, Applebot follows the Googlebot rules.
    if token == "applebot" and not names_group(robots, "applebot") and names_group(robots, "googlebot"):
        token = "googlebot"
    best_len, chosen = -1, []
    for agents, rules in robots["groups"]:
        for a in agents:
            if a != "*" and token == a:
                if len(a) > best_len:
                    best_len, chosen = len(a), list(rules)
                elif len(a) == best_len:
                    chosen += rules
    if best_len < 0:
        for agents, rules in robots["groups"]:
            if "*" in agents:
                chosen += rules
    return chosen, best_len >= 0


def decide(robots, token, url_or_path):
    """(allowed, matching_rule or None). Accepts a full URL or a path."""
    parts = urllib.parse.urlsplit(url_or_path)
    path = (parts.path or "/") + (("?" + parts.query) if parts.query else "")
    if not url_or_path.startswith(("http://", "https://")):
        path = url_or_path or "/"
    path = _norm_path(path)
    chosen, _ = rules_for(robots, token)
    verdict, length, rule = True, -1, None
    for allow, pattern in chosen:
        if not pattern:
            continue  # empty Disallow = allow everything
        if _rule_regex(_norm_path(pattern)).match(path):
            plen = len(pattern)
            if plen > length or (plen == length and allow):
                verdict, length, rule = allow, plen, f"{'Allow' if allow else 'Disallow'}: {pattern}"
    return verdict, rule


def allows(robots, token, url_or_path):
    return decide(robots, token, url_or_path)[0]


def build(policy, sitemap_urls, disallow=(), allow_assets=("/assets/", "/static/")):
    """Write a robots.txt from an AI policy dict: {'search': True, 'ai_search': True, 'ai_train': False}."""
    lines = ["# robots.txt generated by the seo-aeo-geo skill. Test every rule: rules match by prefix.", ""]
    train_block = [c for c in CRAWLERS if c[3] in ("ai-train", "ai-train-control")]
    search_ai = [c for c in CRAWLERS if c[3] in ("ai-search", "ai-user")]
    signal = "search=yes, ai-input={}, ai-train={}".format("yes" if policy.get("ai_search", True) else "no",
                                                         "yes" if policy.get("ai_train", True) else "no")
    lines += ["User-agent: *", f"Content-Signal: {signal}"]
    lines += [f"Allow: {a}" for a in allow_assets]
    lines += [f"Disallow: {d}" for d in disallow]
    lines.append("")
    if not policy.get("ai_train", True):
        lines += [f"User-agent: {TRAINING_OPTOUT_TOKEN}"]
        for name, token, _, _ in train_block:
            lines += [f"User-agent: {name}"]
        lines += ["Disallow: /", ""]
    if not policy.get("ai_search", True):
        for name, token, _, _ in search_ai:
            lines += [f"User-agent: {name}"]
        lines += ["Disallow: /", ""]
    for sm in sitemap_urls:
        lines.append(f"Sitemap: {sm}")
    return "\n".join(lines).rstrip() + "\n"
