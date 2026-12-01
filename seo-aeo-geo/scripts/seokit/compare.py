"""Compare two runs of any tool (report.json / audit.json): what is new, fixed, still open, and how scores moved."""


def _key(f):
    return f["id"]


def compare(before, after):
    b = {_key(f): f for f in before.get("findings", [])}
    a = {_key(f): f for f in after.get("findings", [])}
    out = {"before": before.get("audited_at") or before.get("created_at") or before.get("checked_at"),
           "after": after.get("audited_at") or after.get("created_at") or after.get("checked_at"),
           "fixed": [{"id": k, "title": b[k]["title"], "severity": b[k]["severity"]} for k in b if k not in a],
           "new": [{"id": k, "title": a[k]["title"], "severity": a[k]["severity"]} for k in a if k not in b],
           "still_open": [], "scores": {}}
    for k in a:
        if k in b:
            ch = {"id": k, "title": a[k]["title"], "severity": a[k]["severity"]}
            if a[k]["severity"] != b[k]["severity"]:
                ch["severity_was"] = b[k]["severity"]
            nb, na = b[k].get("evidence_total", len(b[k].get("evidence", []))), a[k].get("evidence_total", len(a[k].get("evidence", [])))
            if nb != na:
                ch["affected_was"], ch["affected_now"] = nb, na
            out["still_open"].append(ch)
    for p in ("seo", "aeo", "geo", "overall"):
        sb, sa = (before.get("scores") or {}).get(p), (after.get("scores") or {}).get(p)
        if sb is not None and sa is not None:
            out["scores"][p] = {"before": sb, "after": sa, "change": sa - sb}
    return out


def to_markdown(c):
    lines = [f"# Before / after: {c['before']} → {c['after']}", ""]
    if c["scores"]:
        lines += ["| Score | Before | After | Change |", "|---|---|---|---|"]
        lines += [f"| {k.upper()} | {v['before']} | {v['after']} | {v['change']:+d} |" for k, v in c["scores"].items()]
        lines.append("")
    for key, label in (("fixed", "Fixed"), ("new", "New"), ("still_open", "Still open")):
        lines.append(f"## {label} ({len(c[key])})")
        for f in c[key]:
            extra = ""
            if "affected_was" in f:
                extra = f" (affected {f['affected_was']} → {f['affected_now']})"
            if "severity_was" in f:
                extra += f" (severity {f['severity_was']} → {f['severity']})"
            lines.append(f"- [{f['severity']}] {f['title']} `{f['id']}`{extra}")
        lines.append("")
    return "\n".join(lines)
