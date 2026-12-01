"""Findings and scores shared by every tool."""

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
PENALTY = {"critical": 25, "high": 10, "medium": 4, "low": 1.5, "info": 0}
PILLARS = ("seo", "aeo", "geo")
# area -> (reference file, pillars it affects)
AREAS = {
    "technical": ("references/02-technical.md", ("seo", "aeo", "geo")),
    "onpage": ("references/03-on-page.md", ("seo", "aeo")),
    "schema": ("references/04-structured-data.md", ("seo", "aeo", "geo")),
    "ai": ("references/05-ai-answer-engines.md", ("aeo", "geo")),
    "content": ("references/05-ai-answer-engines.md", ("seo", "aeo", "geo")),
    "indexing": ("references/07-indexing.md", ("seo",)),
    "speed": ("references/08-speed.md", ("seo",)),
    "links": ("references/02-technical.md", ("seo",)),
    "trust": ("references/09-off-site.md", ("seo", "aeo", "geo")),
    "security": ("references/02-technical.md", ("seo",)),
}


class Findings:
    def __init__(self):
        self.items = []

    def add(self, fid, severity, area, title, detail="", evidence=None, who="agent", effort="S", pillars=None):
        ref, default_pillars = AREAS.get(area, ("", PILLARS))
        ev = list(evidence or [])
        self.items.append({"id": fid, "severity": severity, "area": area, "title": title, "detail": detail,
                           "evidence": ev[:15], "evidence_total": len(ev), "fix": ref, "who": who,
                           "effort": effort, "pillars": list(pillars or default_pillars)})

    def has(self, fid):
        return any(f["id"] == fid for f in self.items)

    def sorted(self):
        return sorted(self.items, key=lambda f: (SEVERITY_ORDER[f["severity"]], f["area"], f["id"]))


def scores(findings):
    """0-100 per pillar: 100 minus severity penalties, each finding counted once per pillar it affects."""
    out = {}
    for p in PILLARS:
        pen = sum(PENALTY[f["severity"]] for f in findings if p in f["pillars"])
        out[p] = max(0, round(100 - pen))
    out["overall"] = round(sum(out[p] for p in PILLARS) / len(PILLARS))
    return out
