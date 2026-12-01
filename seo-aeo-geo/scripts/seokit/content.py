"""Content checks for AEO and GEO: is this page easy for an answer engine to lift, trust and cite?

Signals and their basis:
- answer-first openings and question headings with short self-contained answers (how AI Overviews, featured snippets
  and LLM retrieval pick passages; Google "AI features and your website" guidance on helpful, people-first content)
- statistics, quotations and cited sources (the GEO study, Aggarwal et al., KDD 2024: adding statistics, quotations and
  sources raised visibility in generative answers by roughly 30-40 % in their benchmark)
- lists and tables, short paragraphs (passages that stand alone are easier to quote)
- freshness dates, a named author or organisation (trust signals that Google's quality raters look for)
- no marketing filler (fluency and specificity beat adjectives)

The score is a guide for writing, not a ranking factor by itself.
"""
import datetime as dt
import re

QUESTION_START = re.compile(
    r"^(what|how|why|when|where|which|who|whose|can|could|does|do|did|is|are|should|will|would|was|were|"
    r"ما|ماذا|كيف|لماذا|متى|أين|هل|من|كم|أي)\b", re.I)
STAT = re.compile(r"(\d[\d,.]*\s?(%|percent|per cent|km|kg|mm|cm|m²|sqm|hours?|days?|years?|months?|minutes?|"
                  r"sar|usd|eur|\$|€|£|x\b)|\b(19|20)\d{2}\b|\d+(\.\d+)?\s?(million|billion|thousand|k\b))", re.I)
FILLER = ["world-class", "world class", "cutting-edge", "cutting edge", "state-of-the-art", "best-in-class",
          "one-stop", "one stop shop", "holistic", "seamless", "seamlessly", "synergy", "leverage", "game-changer",
          "game changer", "unlock the power", "unleash", "elevate your", "in today's fast-paced", "in today’s fast-paced",
          "look no further", "trusted partner", "second to none", "unparalleled", "unrivaled", "unrivalled",
          "revolutionize", "revolutionise", "delve", "tapestry", "navigate the complexities", "end-to-end solutions",
          "innovative solutions", "top-notch", "cater to all your needs", "your satisfaction is our priority"]
WEAK_OPENERS = re.compile(r"^(welcome to|we are|we're|at \w+,? we|our company|thank you for visiting|hello)", re.I)
NOT_QUESTIONS = re.compile(r"^(who we are|what we do|what we offer|how it works|how we work|why choose us|why us|"
                           r"what (our )?(clients|customers) say|who we serve|what's new|whats new)\b", re.I)


def is_question(heading):
    h = heading.strip()
    if h.endswith(("?", "؟")):
        return True
    return bool(QUESTION_START.match(h)) and len(h.split()) >= 4 and not NOT_QUESTIONS.match(h)


def is_authoritative(url):
    try:
        host = url.split("/")[2].lower().split(":")[0]
    except IndexError:
        return False
    return any(host == d.lstrip(".") or host.endswith(d if d.startswith(".") else "." + d) or
               (d.startswith(".") and (host.endswith(d) or (d + ".") in host + "."))
               for d in AUTHORITY_TLDS) or bool(re.search(r"\.(gov|edu|ac|mil)(\.[a-z]{2})$", host))


AUTHORITY_TLDS = (".gov", ".edu", ".int", ".mil", "wikipedia.org", "who.int", "europa.eu", "iso.org", "nfpa.org",
                  "w3.org", "ietf.org", "gov.sa", "edu.sa", "un.org", "oecd.org", "nih.gov", "ncbi.nlm.nih.gov")


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?؟])\s+", text) if len(s.split()) >= 3]


def _syllables(word):
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1:
        n -= 1
    return max(1, n)


def flesch(text):
    """Flesch reading ease for English text; None for other scripts."""
    words = re.findall(r"[A-Za-z]+", text)
    if len(words) < 100:
        return None
    sents = max(1, len(_sentences(text)))
    syl = sum(_syllables(w) for w in words)
    return round(206.835 - 1.015 * (len(words) / sents) - 84.6 * (syl / len(words)), 1)


def analyze(page, host=None, brand=None, today=None):
    today = today or dt.date.today()
    blocks = page.main_blocks
    paras = page.paragraphs(min_words=8)
    text = page.main_text or page.text
    body_words = len(re.findall(r"\w+", text))
    res = {"url": page.url, "words": body_words, "signals": {}, "suggestions": [], "score": 0}
    s = res["signals"]

    # 1. answer-first opening: first real paragraph after the H1
    first = None
    seen_h1 = False
    for tag, btext in blocks:
        if tag == "h1":
            seen_h1 = True
            continue
        if seen_h1 and tag == "p" and len(btext.split()) >= 12:
            first = btext
            break
    if first is None and paras:
        first = paras[0]
    s["first_paragraph_words"] = len(first.split()) if first else 0
    s["answer_first"] = bool(first) and 12 <= len(first.split()) <= 90 and not WEAK_OPENERS.match(first)
    if first and WEAK_OPENERS.match(first):
        s["weak_opener"] = first[:80]

    # 2. question headings followed by a short answer
    q_heads, answered = [], 0
    for i, (tag, btext) in enumerate(blocks):
        if tag in ("h2", "h3", "h4", "summary", "dt") and is_question(btext):
            q_heads.append(btext)
            nxt = next((t for tg, t in blocks[i + 1:i + 4] if tg in ("p", "dd", "li")), "")
            if 15 <= len(nxt.split()) <= 90:
                answered += 1
    s["question_headings"] = len(q_heads)
    s["questions_with_short_answer"] = answered

    # 3. GEO-study signals
    stats = STAT.findall(text)
    s["statistics"] = len(stats)
    s["stats_per_500_words"] = round(len(stats) * 500 / max(body_words, 1), 1)
    s["quotations"] = page.main_counts.get("blockquote", 0) + page.main_counts.get("q", 0) + len(re.findall(r"[“\"][^”\"]{20,200}[”\"]\s*[—–-]\s*\w+", text))
    ext = page.external_links(host) if host else []
    s["outbound_citations"] = len(ext)
    s["authoritative_citations"] = sum(1 for a in ext if is_authoritative(a["href"]))

    # 4. structure
    s["lists"] = page.main_counts.get("ul", 0) + page.main_counts.get("ol", 0)
    s["tables"] = page.main_counts.get("table", 0)
    s["h2_count"] = sum(1 for lvl, _ in page.headings if lvl == 2)
    long_paras = [p for p in paras if len(p.split()) > 150]
    s["long_paragraphs"] = len(long_paras)
    sent = _sentences(text)
    s["avg_sentence_words"] = round(sum(len(x.split()) for x in sent) / len(sent), 1) if sent else 0
    s["flesch_reading_ease"] = flesch(text)

    # 5. trust and freshness
    dates = page.dates()
    s["dates"] = dates
    newest = None
    for v in dates.values():
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v))
        if m:
            try:
                d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:  # "0000-00-00" (WordPress) or "2024-02-30"
                continue
            if d > today + dt.timedelta(days=2):
                continue  # a future date is not a real update
            newest = max(newest, d) if newest else d
    s["days_since_update"] = (today - newest).days if newest else None
    author = page.meta.get("author") or any(isinstance(it.get("author"), (dict, list)) for it in page.ld_items)
    s["author_or_publisher"] = bool(author) or any(it.get("publisher") for it in page.ld_items)
    lower = text.lower()
    s["filler_phrases"] = sorted({f for f in FILLER if f in lower})
    if brand:
        s["brand_mentions"] = lower.count(brand.lower())

    # score (100) and suggestions
    score, sug = 0, res["suggestions"]

    def award(cond, pts, advice):
        nonlocal score
        if cond:
            score += pts
        elif advice:
            sug.append(advice)

    award(body_words >= 300, 10, f"Thin page: {body_words} words of text. Add specific facts buyers need (specs, "
                                  "prices, steps, places, delivery terms) - aim for 300+ useful words.")
    award(s["answer_first"], 15, "Open with a 1-3 sentence direct answer under the H1: what this is, for whom, where, "
                                 "key number. No 'Welcome to…'.")
    award(s["question_headings"] >= 2, 10, "Add 3-5 real buyer questions as H2/H3 headings (from Search Console "
                                            "queries, People Also Ask, sales e-mails).")
    award(answered >= 2, 10, "Answer each question heading in the next paragraph in 40-60 words that make sense on "
                             "their own (no 'as mentioned above').")
    award(s["stats_per_500_words"] >= 2, 10, "Add concrete numbers: prices, sizes, counts, dates, percentages, lead "
                                              "times (GEO study: statistics raised AI visibility).")
    award(s["authoritative_citations"] >= 1 or s["outbound_citations"] >= 2, 10,
          "Cite sources: link standards, manufacturers, official or research pages that back your claims.")
    award(s["quotations"] >= 1, 5, "Add a short quotation from a named expert, customer or standard, with attribution.")
    award(s["lists"] + s["tables"] >= 1, 10, "Use a list or comparison table for specs, steps or options; answer "
                                             "engines lift structured blocks well.")
    award(not long_paras, 5, f"{len(long_paras)} paragraph(s) over 150 words: split into short passages of one idea each.")
    award(s["days_since_update"] is not None and s["days_since_update"] <= 365, 5,
          "Show a visible 'last updated' date and set dateModified in the markup when the content really changes.")
    award(s["author_or_publisher"], 5, "Name the author or the company behind the content (author/publisher in markup, "
                                       "a byline or an About link).")
    award(not s["filler_phrases"], 5, "Replace marketing filler with facts: " + ", ".join(s["filler_phrases"][:6]))
    res["score"] = score
    return res


CTA_WORDS = re.compile(
    r"\b(buy|order|add to (cart|basket)|checkout|shop now|request (a )?(quote|demo|call|callback)|get (a )?(quote|"
    r"started|demo|in touch|pricing)|book|schedule|contact|call (us|now)|sign ?up|register|start (free|now|your)|"
    r"try (it )?(free|now)|download|subscribe|enquire|inquire|whatsapp|talk to|apply now|join)\b|"
    r"(اطلب|اشتر|اتصل|احجز|تواصل|سجل|ابدأ|حمّل|أضف إلى السلة|اطلب عرض سعر)", re.I)
SUMMARY_HEAD = re.compile(r"(key takeaways?|summary|tl;?dr|at a glance|in short|quick answer|in brief|highlights|"
                          r"الخلاصة|ملخص|باختصار)", re.I)
PROOF = re.compile(r"(testimonial|case stud(y|ies)|our clients|customers say|what (our )?clients say|success stor|"
                   r"trusted by|projects? (completed|delivered)|reviews?\b|آراء العملاء|دراسة حالة|مشاريعنا)", re.I)
VIDEO_HOSTS = ("youtube.com/embed", "youtube-nocookie.com", "player.vimeo.com", "youtu.be", "wistia", "loom.com/embed")


def components(page):
    """The building blocks that winning pages tend to have; used by the content score and the competitor gap tool."""
    blocks = page.main_blocks
    first_h2 = next((i for i, (t, _) in enumerate(blocks) if t == "h2"), len(blocks))
    early_items = [x for t, x in blocks[:first_h2] if t == "li"]
    summary_head = any(t in ("h2", "h3", "h4", "strong", "p") and SUMMARY_HEAD.search(x) and len(x) < 60
                       for t, x in blocks)
    q_heads = [x for t, x in blocks if t in ("h2", "h3", "h4", "summary", "dt") and is_question(x)]
    ctas = [c for c in page.ctas_raw if c["text"] and CTA_WORDS.search(c["text"]) and len(c["text"]) <= 60]
    author_links = [a for a in page.anchors if "linkedin.com/in/" in a["href"] or "author" in a["rel"]
                    or "/author/" in a["href"]]
    persons = [it for it in page.ld_items if "Person" in str(it.get("@type"))]
    text = page.main_text or page.text
    return {
        "words": len(re.findall(r"\w+", text)),
        "h2": sum(1 for lvl, _ in page.headings if lvl == 2),
        "summary_box": bool(summary_head or 3 <= len(early_items) <= 8),
        "faq_questions": len(q_heads),
        "faq_markup": "FAQPage" in page.ld_types,
        "comparison_table": any(t == "th" for t, _ in blocks) or page.main_counts.get("table", 0) > 0,
        "lists": page.main_counts.get("ul", 0) + page.main_counts.get("ol", 0),
        "images": len(page.imgs),
        "video": any(any(h in (src or "") for h in VIDEO_HOSTS) for src in page.iframes) or bool(page.videos)
                 or "VideoObject" in page.ld_types,
        "author": bool(page.meta.get("author") or author_links or persons
                       or any(isinstance(it.get("author"), (dict, list)) for it in page.ld_items)),
        "author_profile_link": bool(author_links) or any(p.get("sameAs") for p in persons),
        "ctas": len(ctas),
        "cta_positions": sorted({round(c["pos"], 1) for c in ctas}),
        "cta_texts": sorted({c["text"][:40] for c in ctas})[:10],
        "social_proof": bool(PROOF.search(text)) or "Review" in page.ld_types or "AggregateRating" in page.ld_types,
        "statistics": len(STAT.findall(text)),
        "outbound_links": len(page.external_links(page.url.split("/")[2])),
        "dates": bool(page.dates()),
        "schema_types": page.ld_types,
    }


def gap(ours, competitors):
    """Compare our page's components with competitor pages: what do most of them have that we lack?"""
    rows, missing = [], []
    keys = ["words", "h2", "faq_questions", "statistics", "images", "lists", "ctas", "outbound_links"]
    flags = ["summary_box", "comparison_table", "video", "author", "author_profile_link", "social_proof", "dates",
             "faq_markup"]
    n = len(competitors)
    if not n:
        return {"rows": [], "missing": []}
    for k in keys:
        vals = sorted(c[k] for c in competitors)
        median = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
        rows.append({"component": k, "ours": ours[k], "competitor_median": median, "competitor_max": vals[-1]})
        if ours[k] < 0.7 * median and median > 0:
            missing.append(f"{k}: ours {ours[k]} vs competitor median {median}")
    for f in flags:
        have = sum(1 for c in competitors if c[f])
        rows.append({"component": f, "ours": ours[f], "competitors_with_it": f"{have}/{n}"})
        if not ours[f] and have * 2 >= n:
            missing.append(f"{f}: {have} of {n} competitors have it, we don't")
    their_types = {}
    for c in competitors:
        for t in c["schema_types"]:
            their_types[t] = their_types.get(t, 0) + 1
    for t, cnt in sorted(their_types.items()):
        if t not in ours["schema_types"] and cnt * 2 >= n:
            missing.append(f"schema {t}: {cnt} of {n} competitors use it")
    return {"rows": rows, "missing": missing}
