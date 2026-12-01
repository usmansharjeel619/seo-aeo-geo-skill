"""IndexNow: tell Bing, Yandex, Seznam, Naver and others which URLs changed. Google does not use IndexNow.

Safe by default: dry run unless --send; a daily cap; a key file check before sending; never on staging hosts.
"""
import datetime as dt
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .net import raw_fetch

ENDPOINT = "https://api.indexnow.org/indexnow"
STAGING_WORDS = {"staging", "stage", "dev", "test", "qa", "preview", "sandbox", "uat"}


def looks_like_staging(host):
    """True for localhost, IP addresses and hosts with a staging word in a non-final label (staging.x.com, x.dev.y.com).
    The top-level domain itself (web.dev, my.app) is not a staging marker."""
    host = host.split(":")[0].lower()
    if host in ("localhost",) or host.endswith(".localhost") or re.fullmatch(r"[\d.]+|\[[0-9a-f:]+\]", host):
        return True
    labels = host.split(".")[:-1]
    return any(l in STAGING_WORDS or l.split("-")[0] in STAGING_WORDS for l in labels)


def check_key(host, key, key_location=None):
    loc = key_location or f"https://{host}/{key}.txt"
    r = raw_fetch(loc)
    body = r["body"].decode("utf-8", "replace").strip() if r["status"] == 200 else ""
    return {"key_location": loc, "status": r["status"], "ok": body == key,
            "problem": None if body == key else ("key file not found" if r["status"] != 200 else "key file content differs")}


def submit(urls, key, key_location=None, send=False, cap=200):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key or ""):
        return {"error": "IndexNow key must be 8-128 characters: letters, digits, dashes"}
    hosts = {urllib.parse.urlsplit(u).netloc for u in urls}
    if len(hosts) != 1:
        return {"error": f"one host per submission, got {sorted(hosts)}"}
    host = hosts.pop()
    if looks_like_staging(host):
        return {"error": f"{host} looks like a staging/test host: IndexNow stays off there"}
    urls = list(dict.fromkeys(urls))[:cap]
    payload = {"host": host, "key": key, "urlList": urls}
    if key_location:
        payload["keyLocation"] = key_location
    out = {"host": host, "count": len(urls), "capped_at": cap, "dry_run": not send,
           "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    keycheck = check_key(host, key, key_location)
    out["key_check"] = keycheck
    if not send:
        out["would_send"] = urls[:10] + (["…"] if len(urls) > 10 else [])
        return out
    if not keycheck["ok"]:
        out["error"] = f"not sent: {keycheck['problem']} at {keycheck['key_location']}"
        return out
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out["response"] = r.status
    except urllib.error.HTTPError as e:
        out["response"] = e.code
        out["meaning"] = {400: "bad request", 403: "key not valid (key file not found or not verified yet: retry later)",
                          422: "URLs do not belong to the host or key mismatch", 429: "too many requests"}.get(e.code)
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:200]
    return out
