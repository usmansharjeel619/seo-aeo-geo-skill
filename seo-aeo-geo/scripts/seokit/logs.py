"""Which search and AI crawlers really visit, from the server's access log (combined/common log format).

Verifies claimed crawlers against the official IP ranges published by Google, Bing, OpenAI and Perplexity, so spoofed
user agents are not counted. Output is aggregate counts only (no visitor IPs are printed or stored).
"""
import collections
import ipaddress
import json
import re
import urllib.parse

from .net import raw_fetch
from .robots import CRAWLERS

IP_RANGES = {
    "googlebot": "https://developers.google.com/static/search/apis/ipranges/googlebot.json",
    "bingbot": "https://www.bing.com/toolbox/bingbot.json",
    "gptbot": "https://openai.com/gptbot.json",
    "oai-searchbot": "https://openai.com/searchbot.json",
    "chatgpt-user": "https://openai.com/chatgpt-user.json",
    "perplexitybot": "https://www.perplexity.ai/perplexitybot.json",
    "perplexity-user": "https://www.perplexity.ai/perplexity-user.json",
}
LINE = re.compile(r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+)[^"]*" (?P<status>\d{3}) '
                  r'(?P<size>\S+)(?: "(?P<ref>[^"]*)" "(?P<ua>[^"]*)")?')
AI_REFERRERS = {"chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT", "perplexity.ai": "Perplexity",
                "gemini.google.com": "Gemini", "copilot.microsoft.com": "Copilot", "claude.ai": "Claude",
                "you.com": "You.com", "duckduckgo.com": "DuckDuckGo", "bing.com": "Bing", "google.": "Google"}


def load_ranges(tokens=None, fetch=raw_fetch):
    nets = {}
    for token, url in IP_RANGES.items():
        if tokens and token not in tokens:
            continue
        r = fetch(url)
        try:
            data = json.loads(r["body"].decode("utf-8", "replace"))
        except ValueError:
            continue
        found = re.findall(r'"ipv[46]Prefix"\s*:\s*"([^"]+)"', json.dumps(data))
        nets[token] = [ipaddress.ip_network(p, strict=False) for p in found]
    return nets


def identify(ua):
    ua = (ua or "").lower()
    best = None
    for name, token, _, purpose in CRAWLERS:
        if purpose == "ai-train-control":
            continue  # robots.txt tokens only, they never appear as a user agent
        t = token
        if t in ua and (best is None or len(t) > len(best[1])):
            best = (name, t, purpose)
    return best


def analyze(lines, ranges=None):
    ranges = ranges or {}
    bots = collections.defaultdict(lambda: {"hits": 0, "verified": 0, "spoofed": 0, "unverifiable": 0,
                                            "status": collections.Counter(), "paths": collections.Counter()})
    referrals, total, parsed = collections.Counter(), 0, 0
    for line in lines:
        total += 1
        m = LINE.match(line.strip())
        if not m:
            continue
        parsed += 1
        ua, ip = m.group("ua") or "", m.group("ip")
        ref = (m.group("ref") or "").lower()
        if re.search(r"[?&]utm_source=chatgpt\.com\b", m.group("path")):
            referrals["ChatGPT (utm_source)"] += 1
        elif ref and ref != "-":
            try:
                rhost = urllib.parse.urlsplit(ref).netloc.split(":")[0]
            except ValueError:
                rhost = ""
            for host, name in AI_REFERRERS.items():
                if name in ("Bing", "Google", "DuckDuckGo"):
                    continue
                if rhost == host or rhost.endswith("." + host):
                    referrals[name] += 1
                    break
        who = identify(ua)
        if not who:
            continue
        name, token, purpose = who
        b = bots[name]
        b["purpose"] = purpose
        b["hits"] += 1
        b["status"][m.group("status")] += 1
        b["paths"][m.group("path").split("?")[0]] += 1
        if token in ranges:
            try:
                addr = ipaddress.ip_address(ip)
                ok = any(addr in n for n in ranges[token])
            except ValueError:
                ok = False
            b["verified" if ok else "spoofed"] += 1
        else:
            b["unverifiable"] += 1
    out = {"lines": total, "parsed": parsed, "crawlers": {}, "ai_referrals": dict(referrals.most_common())}
    for name, b in sorted(bots.items(), key=lambda kv: -kv[1]["hits"]):
        out["crawlers"][name] = {"purpose": b["purpose"], "hits": b["hits"], "verified": b["verified"],
                                 "spoofed": b["spoofed"], "unverifiable": b["unverifiable"],
                                 "status": dict(b["status"].most_common(6)), "top_paths": b["paths"].most_common(8)}
    return out
