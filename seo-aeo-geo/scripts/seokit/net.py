"""Polite HTTP client: standard library only, never raises, records redirect chains, caches responses.

Every tool goes through one Fetcher, so the whole run shares one delay, one request budget and one cache.
"""
import gzip
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

# CDNs block default script user agents, so the tools identify as a normal browser plus a marker.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0 Safari/537.36 seo-aeo-geo-skill")
MOBILE_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/131.0 Mobile Safari/537.36 seo-aeo-geo-skill")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib API
        return None


def _build_opener():
    """http/https only: no file://, ftp:// or data: handlers, so a hostile redirect cannot read local files."""
    op = urllib.request.OpenerDirector()
    for h in (urllib.request.ProxyHandler(), urllib.request.UnknownHandler(), urllib.request.HTTPHandler(),
              urllib.request.HTTPSHandler(), urllib.request.HTTPDefaultErrorHandler(), _NoRedirect(),
              urllib.request.HTTPErrorProcessor()):
        op.add_handler(h)
    return op


_OPENER = _build_opener()
_SAFE_PATH = "/%:@!$&'()*+,;=~-._"


def iri_to_uri(url):
    """Percent-encode non-ASCII characters (Arabic slugs, accents) and spaces; leave valid escapes alone."""
    try:
        parts = urllib.parse.urlsplit(url.strip())
        host = parts.hostname.encode("idna").decode("ascii") if parts.hostname and not parts.hostname.isascii() else None
    except (ValueError, UnicodeError):
        return url
    netloc = parts.netloc
    if host:
        netloc = netloc.replace(parts.hostname, host)
    path = urllib.parse.quote(parts.path, safe=_SAFE_PATH)
    query = urllib.parse.quote(parts.query, safe=_SAFE_PATH + "?/")
    return urllib.parse.urlunsplit((parts.scheme, netloc, path, query, parts.fragment))


def _decode_body(body, headers):
    enc = headers.get("content-encoding", "").lower()
    try:
        if body[:2] == b"\x1f\x8b" or enc == "gzip":
            return gzip.decompress(body)
        if enc == "deflate":
            return zlib.decompress(body)
    except (OSError, EOFError, zlib.error):
        pass
    return body


def raw_fetch(url, ua=BROWSER_UA, method="GET", follow=True, timeout=20, max_bytes=5_000_000, extra_headers=None):
    """One request with a manual redirect loop. Returns a dict; network problems are reported, not raised."""
    chain, current, start = [], iri_to_uri(url), time.time()
    for _ in range(10):
        headers = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                   "Accept-Language": "en", "Accept-Encoding": "gzip"}
        headers.update(extra_headers or {})
        try:
            scheme = urllib.parse.urlsplit(current).scheme
        except ValueError:
            scheme = ""
        if scheme not in ("http", "https"):
            return {"url": url, "final_url": current, "status": None, "error": f"not an http(s) URL: {current[:120]}",
                    "headers": {}, "body": b"", "chain": chain, "elapsed": round(time.time() - start, 3)}
        try:
            req = urllib.request.Request(current, headers=headers, method=method)
            resp = _OPENER.open(req, timeout=timeout)
            status, hdr_obj = resp.status, resp.headers
            body = resp.read(max_bytes) if method != "HEAD" else b""
        except urllib.error.HTTPError as err:
            status, hdr_obj = err.code, err.headers
            try:
                body = err.read(max_bytes) if method != "HEAD" else b""
            except Exception:  # noqa: BLE001
                body = b""
        except Exception as err:  # noqa: BLE001 - network errors are findings, not crashes
            return {"url": url, "final_url": current, "status": None, "error": f"{type(err).__name__}: {err}"[:300],
                    "headers": {}, "body": b"", "chain": chain, "elapsed": round(time.time() - start, 3)}
        hdrs = {}
        for k, v in (hdr_obj.items() if hdr_obj else []):
            k = k.lower()
            hdrs[k] = f"{hdrs[k]}, {v}" if k in hdrs and k in ("x-robots-tag", "link", "set-cookie") else v
        if status in (301, 302, 303, 307, 308) and follow and hdrs.get("location"):
            chain.append((status, current))
            try:
                current = iri_to_uri(urllib.parse.urljoin(current, hdrs["location"]))
            except ValueError:
                return {"url": url, "final_url": current, "status": status, "error": "invalid redirect Location",
                        "headers": hdrs, "body": b"", "chain": chain, "elapsed": round(time.time() - start, 3)}
            continue
        truncated = method != "HEAD" and len(body) >= max_bytes
        return {"url": url, "final_url": current, "status": status, "error": None, "headers": hdrs,
                "body": _decode_body(body, hdrs), "chain": chain, "elapsed": round(time.time() - start, 3),
                "truncated": truncated}
    return {"url": url, "final_url": current, "status": None, "error": "too many redirects", "headers": {},
            "body": b"", "chain": chain, "elapsed": round(time.time() - start, 3)}


def text_of(res):
    """Decode a response body using the charset from the header or the <meta charset>."""
    body = res.get("body") or b""
    ctype = res.get("headers", {}).get("content-type", "")
    m = re.search(r"charset=[\"']?([\w-]+)", ctype, re.I) or re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:2048], re.I)
    charset = m.group(1) if m else "utf-8"
    if isinstance(charset, bytes):
        charset = charset.decode("ascii", "ignore")
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def is_html(res):
    ctype = res.get("headers", {}).get("content-type", "")
    return "html" in ctype or (not ctype and b"<html" in (res.get("body") or b"")[:2000].lower())


class Fetcher:
    """Shared, polite fetcher: a minimum delay between requests, a request budget and a response cache."""

    def __init__(self, delay=1.0, budget=400, timeout=20, ua=BROWSER_UA):
        self.delay, self.budget, self.timeout, self.ua = max(0.0, delay), budget, timeout, ua
        self.count, self._last, self._cache = 0, 0.0, {}

    def get(self, url, ua=None, method="GET", follow=True, cache=True, extra_headers=None, max_bytes=5_000_000):
        ua = ua or self.ua
        key = (url, ua, method, follow, max_bytes)
        if cache and key in self._cache:
            return self._cache[key]
        if self.count >= self.budget:
            return {"url": url, "final_url": url, "status": None, "error": "request budget used up", "headers": {},
                    "body": b"", "chain": [], "elapsed": 0}
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        res = raw_fetch(url, ua=ua, method=method, follow=follow, timeout=self.timeout, extra_headers=extra_headers,
                        max_bytes=max_bytes)
        self._last = time.time()
        self.count += 1
        if cache:
            self._cache[key] = res
        return res

    def head_or_get(self, url):
        """Status check for links: HEAD first, GET when the server refuses HEAD."""
        res = self.get(url, method="HEAD")
        if (res["status"] is None or res["status"] >= 400) and res.get("error") != "request budget used up":
            res = self.get(url)
        return res


def absolute(url):
    """Add https:// when the user typed a bare host like example.com/page."""
    url = (url or "").strip()
    return url if "://" in url else "https://" + url.lstrip("/")


def same_site(url, host):
    """True when url is on host or its www/non-www twin."""
    try:
        h = urllib.parse.urlsplit(url).netloc.lower()
    except ValueError:
        return False
    bare = host.lower()[4:] if host.lower().startswith("www.") else host.lower()
    return h in (bare, "www." + bare)


def normalize(url, base=None):
    """Absolute, percent-encoded URL without fragment; keeps the query. None for non-http or malformed links."""
    try:
        if base:
            url = urllib.parse.urljoin(base, url.strip())
        parts = urllib.parse.urlsplit(iri_to_uri(url))
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    path = parts.path or "/"
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.lower(), path, parts.query, ""))
