"""Parse one HTML page into the facts every check needs (standard library only)."""
import json
import re
import urllib.parse
from html.parser import HTMLParser

BLOCK_TAGS = {"p", "li", "td", "th", "dd", "dt", "blockquote", "figcaption", "h1", "h2", "h3", "h4", "h5", "h6",
              "summary", "caption", "pre"}
SKIP_TAGS = {"script", "style", "noscript", "template", "svg"}
CHROME = {"nav", "header", "footer", "aside"}
CHROME_ROLES = ("navigation", "banner", "contentinfo")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
ROBOTS_METAS = ("robots", "googlebot", "bingbot")
# X-Robots-Tag directives that contain a colon but are not a "botname:" prefix
_DIRECTIVES_WITH_COLON = ("max-snippet", "max-image-preview", "max-video-preview", "unavailable_after")


def robots_directives(values, bots=("googlebot", "bingbot")):
    """Directives that apply to the main search engines from meta robots values and X-Robots-Tag headers.
    `googlebot: noindex` applies; `otherbot: noindex` does not. Returns a set of lower-case tokens
    (e.g. {'noindex', 'max-snippet:0'})."""
    out = set()
    for value in values:
        current = None
        for part in (value or "").lower().split(","):
            part = part.strip()
            if not part:
                continue
            m = re.match(r"^([a-z0-9_-]+)\s*:\s*(.*)$", part)
            if m and m.group(1) not in _DIRECTIVES_WITH_COLON:
                current, part = m.group(1), m.group(2).strip()
                if not part:
                    continue
            if current is None or current in bots:
                out.add(re.sub(r"\s+", "", part))
    return out


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_count, self.head_count = 0, 0
        self.lang = self.dir = None
        self.base = None
        self.title, self._in_title, self.title_count = "", False, 0
        self.meta, self.robots_metas = {}, []
        self.links, self.headings, self.jsonld, self.imgs, self.anchors = [], [], [], [], []
        self.scripts, self.iframes, self.forms, self.inputs, self.videos = [], [], [], [], []
        self.microdata_types, self.rdfa_types = [], []
        self.blocks = []  # (tag, text) for content analysis
        self.counts = {"table": 0, "ul": 0, "ol": 0, "blockquote": 0, "cite": 0, "time": 0, "nav": 0,
                       "main": 0, "article": 0, "aside": 0, "footer": 0, "header": 0, "details": 0, "q": 0, "dialog": 0}
        self.times = []
        self.app_root = False
        self._skip, self._heading, self._ld, self._buf = 0, None, False, []
        self._block_stack, self._anchor = [], None
        self.text_chunks = []
        self.buttons, self._chars = [], 0
        # page chrome (nav/header/footer/aside or a landmark role): a stack of (tag, open-depth-of-that-tag)
        self._open = {}
        self._chrome_stack = []
        self.main_blocks, self.main_chunks = [], []
        self.main_counts = {"ul": 0, "ol": 0, "table": 0, "blockquote": 0, "q": 0}
        self._in_head = False

    @property
    def _chrome(self):
        return bool(self._chrome_stack)

    def _push_text(self, data):
        if self._block_stack:
            self._block_stack[-1][1].append(data)
        self.text_chunks.append(data)
        self._chars += len(data)
        if not self._chrome:
            self.main_chunks.append(data)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag not in VOID:
            self._open[tag] = self._open.get(tag, 0) + 1
        if a.get("itemtype"):
            self.microdata_types.append(a["itemtype"].rsplit("/", 1)[-1])
        if a.get("typeof"):
            self.rdfa_types.append(a["typeof"])
        if tag == "html":
            self.html_count += 1
            self.lang = self.lang or a.get("lang")
            self.dir = self.dir or a.get("dir")
        elif tag == "head":
            self.head_count += 1
            self._in_head = True
        elif tag == "body":
            self._in_head = False
        elif tag == "base" and a.get("href") and self.base is None:
            self.base = a["href"]
        elif tag == "title" and not self._skip:  # ignore <title> inside inline SVG icons
            self._in_title = True
            self.title_count += 1
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key in ROBOTS_METAS:
                self.robots_metas.append(a.get("content", ""))
            if key:
                self.meta.setdefault(key, a.get("content", ""))
            if a.get("charset"):
                self.meta.setdefault("charset", a["charset"])
        elif tag == "link":
            self.links.append(a)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = [int(tag[1]), ""]
        elif tag == "img":
            self.imgs.append(a)
            if self._anchor is not None and a.get("alt"):
                self._anchor["img_alt"] = (self._anchor.get("img_alt", "") + " " + a["alt"]).strip()
        elif tag == "source" and a.get("srcset"):
            self.imgs.append({**a, "_source": "1"})
        elif tag == "a":
            self._anchor = {"href": a.get("href", ""), "rel": a.get("rel", ""), "text": "", "title": a.get("title", ""),
                            "aria": a.get("aria-label", ""), "pos": self._chars, "cls": a.get("class", ""),
                            "chrome": self._chrome}
            self.anchors.append(self._anchor)
        elif tag == "button" or (tag == "input" and a.get("type", "").lower() == "submit"):
            b = {"href": "", "text": a.get("value", "") if tag == "input" else "", "pos": self._chars,
                 "aria": a.get("aria-label", ""), "cls": a.get("class", "")}
            self.buttons.append(b)
            if tag == "button":
                self._anchor = b
        elif tag == "script":
            st = a.get("type", "").lower().split(";")[0].strip()
            self.scripts.append({"src": a.get("src", ""), "type": st, "async": "async" in a, "defer": "defer" in a,
                                 "in_head": self._in_head})
            if st == "application/ld+json":
                self._ld, self._buf = True, []
        elif tag == "iframe":
            self.iframes.append(a.get("src", ""))
        elif tag == "video":
            self.videos.append(a)
        elif tag == "form":
            self.forms.append({**a, "_inputs": 0})
        elif tag in ("input", "select", "textarea"):
            self.inputs.append(a)
            if self.forms:
                self.forms[-1]["_inputs"] += 1
        elif tag == "time":
            self.times.append(a.get("datetime", ""))
        if tag in self.counts:
            self.counts[tag] += 1
        if tag in self.main_counts and not self._chrome:
            self.main_counts[tag] += 1
        if tag not in VOID and (tag in CHROME or a.get("role") in CHROME_ROLES):
            self._chrome_stack.append((tag, self._open[tag]))
        if tag == "div" and a.get("id") in ("root", "app", "__next", "__nuxt", "svelte", "q-app"):
            self.app_root = True
        if tag in SKIP_TAGS and tag not in VOID:
            self._skip += 1
        if tag in BLOCK_TAGS and not self._skip:
            self._block_stack.append([tag, []])

    def handle_endtag(self, tag):
        depth = self._open.get(tag, 0)
        while self._chrome_stack and self._chrome_stack[-1][0] == tag and self._chrome_stack[-1][1] >= depth:
            self._chrome_stack.pop()
        if depth:
            self._open[tag] = depth - 1
        if tag == "head":
            self._in_head = False
        if tag == "title":
            self._in_title = False
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            self.headings.append((self._heading[0], " ".join(self._heading[1].split())))
            self._heading = None
        elif tag in ("a", "button"):
            self._anchor = None
        if tag == "script" and self._ld:
            self.jsonld.append("".join(self._buf))
            self._ld = False
        if tag in SKIP_TAGS and self._skip and tag not in VOID:
            self._skip -= 1
        if tag in BLOCK_TAGS and self._block_stack:
            # close the innermost open block of this tag
            for i in range(len(self._block_stack) - 1, -1, -1):
                if self._block_stack[i][0] == tag:
                    t, parts = self._block_stack.pop(i)
                    text = " ".join("".join(parts).split())
                    if text:
                        self.blocks.append((t, text))
                        if not self._chrome:
                            self.main_blocks.append((t, text))
                    break

    def handle_data(self, data):
        if self._ld:
            self._buf.append(data)
            return
        if self._in_title:
            self.title += data
            return
        if self._skip:
            return
        if self._heading is not None:
            self._heading[1] += data
        if self._anchor is not None:
            self._anchor["text"] += data
        self._push_text(data)


def parse_jsonld(blocks):
    """Return (items, errors): every dict with an @type anywhere in the JSON-LD (including @graph).
    Items nested as `itemOffered` are marked with the key "_nested_in_offer" (a Product inside an Offer)."""
    items, errors = [], []

    def walk(node, depth=0, parent_key=None):
        if depth > 12:
            return
        if isinstance(node, dict):
            if node.get("@type"):
                if parent_key == "itemOffered":
                    node = dict(node, _nested_in_offer=True)
                items.append(node)
            for k, v in node.items():
                walk(v, depth + 1, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, depth + 1, parent_key)

    for raw in blocks:
        raw = raw.strip()
        if not raw:
            continue
        try:
            walk(json.loads(raw))
        except ValueError as err:
            # common real-world issue: trailing commas or HTML comments; report but keep going
            errors.append(f"{err}"[:160])
    return items, errors


def type_names(item):
    t = item.get("@type")
    return [str(x).rsplit("/", 1)[-1] for x in (t if isinstance(t, list) else [t]) if x]


WORD_RE = re.compile(r"\w+", re.UNICODE)


def _join(base, href):
    try:
        return urllib.parse.urljoin(base, (href or "").strip())
    except ValueError:  # e.g. href="https://[YOUR-DOMAIN]/x"
        return None


class Page:
    """Facts about one page. `url` is the final URL (after redirects)."""

    def __init__(self, url, html, headers=None, status=200, elapsed=0.0):
        self.url, self.status, self.elapsed, self.headers = url, status, elapsed, headers or {}
        self.html = html
        p = _Parser()
        self.parse_error = None
        try:
            p.feed(html)
            p.close()
        except Exception as err:  # noqa: BLE001 - broken HTML must not stop an audit, but it must be visible
            # retry once without the constructs that break HTMLParser (e.g. "<![foo[" marked sections)
            p = _Parser()
            try:
                p.feed(re.sub(r"<!\[(?!CDATA\[)[^>]*>?", "", html))
                p.close()
            except Exception:  # noqa: BLE001
                self.parse_error = f"{type(err).__name__}: {err}"[:200]
        self._p = p
        base = _join(url, p.base) if p.base else url
        base = base or url
        self.title = " ".join(p.title.split())
        self.title_count = p.title_count
        self.meta = p.meta
        self.description = p.meta.get("description", "").strip()
        self.robots_meta = ",".join(m for m in p.robots_metas if m).lower()
        self.x_robots = self.headers.get("x-robots-tag", "").lower()
        self.robots_directives = robots_directives(p.robots_metas + [self.headers.get("x-robots-tag", "")])
        self.lang, self.dir = p.lang, p.dir
        self.html_count, self.head_count = p.html_count, p.head_count
        self.headings = p.headings
        self.h1 = [t for lvl, t in p.headings if lvl == 1]
        self.blocks = p.blocks
        main_text = " ".join(" ".join(p.main_chunks).split())
        use_main = len(WORD_RE.findall(main_text)) >= 30  # fall back when a theme wraps everything in <header>
        self.main_blocks = p.main_blocks if use_main else p.blocks
        self.main_text = main_text if use_main else None
        self.main_counts = p.main_counts if use_main else {k: p.counts.get(k, 0) for k in p.main_counts}
        self.text = " ".join(" ".join(p.text_chunks).split())
        self.words = len(WORD_RE.findall(self.text))
        self.counts, self.times = p.counts, p.times
        self.imgs = [i for i in p.imgs if not i.get("_source")]
        self.scripts, self.iframes, self.forms, self.inputs, self.videos = p.scripts, p.iframes, p.forms, p.inputs, p.videos
        self.app_root = p.app_root
        self.ld_raw = p.jsonld
        self.ld_items, self.ld_errors = parse_jsonld(p.jsonld)
        self.ld_types = sorted({t for it in self.ld_items for t in type_names(it)})
        self.microdata_types = sorted(set(p.microdata_types))
        rel = lambda l: l.get("rel", "").lower().split()  # noqa: E731
        self.canonical_from_header = False
        self.canonicals = [c for c in (_join(base, l.get("href", "")) for l in p.links if "canonical" in rel(l)) if c]
        if not self.canonicals:  # canonical sent as an HTTP header: Link: <https://x.com/a>; rel="canonical"
            for m in re.finditer(r'<([^>]+)>\s*;[^,]*rel="?canonical"?', self.headers.get("link", ""), re.I):
                c = _join(url, m.group(1))
                if c:
                    self.canonicals.append(c)
            self.canonical_from_header = bool(self.canonicals)
        self.hreflang = {}
        for l in p.links:
            if "alternate" in rel(l) and l.get("hreflang"):
                h = _join(base, l.get("href", ""))
                if h:
                    self.hreflang[l["hreflang"].lower()] = h
        self.feeds = [l.get("href") for l in p.links if "alternate" in rel(l) and any(x in l.get("type", "") for x in ("rss", "atom"))]
        self.preloads = [l for l in p.links if "preload" in rel(l)]
        self.stylesheets = [l.get("href", "") for l in p.links if "stylesheet" in rel(l)]
        self.anchors = []
        for a in p.anchors:
            href = a["href"].strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
                continue
            absu = _join(base, href)
            if not absu:
                continue
            self.anchors.append({"href": absu.split("#", 1)[0], "text": " ".join(a["text"].split()),
                                 "rel": a["rel"].lower(), "aria": a["aria"], "title": a["title"],
                                 "img_alt": a.get("img_alt", ""), "chrome": a.get("chrome", False)})
        total = max(p._chars, 1)
        self.text_chars = total
        self.ctas_raw = [{"text": " ".join((x["text"] or x.get("aria", "")).split()), "href": x["href"],
                          "pos": round(x["pos"] / total, 3), "cls": x.get("cls", "")} for x in p.anchors + p.buttons]
        self.mailto = sum(1 for a in p.anchors if a["href"].startswith("mailto:"))
        self.tel = sum(1 for a in p.anchors if a["href"].startswith("tel:"))
        self.og = {k: p.meta.get(k, "") for k in ("og:title", "og:description", "og:image", "og:type", "og:url",
                                                  "og:site_name")}
        self.twitter_card = p.meta.get("twitter:card", "")
        self.viewport = p.meta.get("viewport", "")
        self.generator = p.meta.get("generator", "")
        self.module_scripts = sum(1 for s in p.scripts if s["type"] == "module")

    # -- derived facts
    @property
    def noindex(self):
        return bool({"noindex", "none"} & self.robots_directives)

    @property
    def nosnippet(self):
        return "nosnippet" in self.robots_directives or "max-snippet:0" in self.robots_directives

    @property
    def js_only(self):
        return self.parse_error is None and self.words < 80 and (self.app_root or self.module_scripts > 0)

    def internal_links(self, host):
        from .net import same_site
        return [a for a in self.anchors if same_site(a["href"], host)]

    def external_links(self, host):
        from .net import same_site
        return [a for a in self.anchors if a["href"].startswith("http") and not same_site(a["href"], host)]

    def paragraphs(self, min_words=8):
        return [t for tag, t in self.main_blocks if tag in ("p", "li", "dd", "blockquote", "td") and len(t.split()) >= min_words]

    def dates(self):
        """Published / modified dates found in meta, JSON-LD and <time>."""
        found = {}
        for k in ("article:published_time", "article:modified_time", "og:updated_time", "date", "last-modified"):
            if self.meta.get(k):
                found[k] = self.meta[k]
        for it in self.ld_items:
            for k in ("datePublished", "dateModified"):
                if isinstance(it.get(k), str):
                    found.setdefault(k, it[k])
        if self.times:
            found.setdefault("time", next((t for t in self.times if t), ""))
        return {k: v for k, v in found.items() if v}
