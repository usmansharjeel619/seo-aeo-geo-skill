"""Build JSON-LD from a facts file the owner confirmed (facts.json). Never invents values: missing facts are left out.

facts.json keys (all optional except name and url):
  name, legal_name, alternate_names[], url, logo, description, type (Organization | LocalBusiness subtype | OnlineStore),
  telephone, email, address{street, city, region, postal_code, country}, geo{lat, lng}, opening_hours[] ("Mo-Th 09:00-18:00"),
  same_as[], founded, registration{name, value}, price_range, areas_served[], languages[], parent_organization{name,url}
"""
import json


def organization(f):
    t = f.get("type") or ("LocalBusiness" if f.get("address") else "Organization")
    base = f["url"].rstrip("/")
    o = {"@context": "https://schema.org", "@type": t, "@id": f"{base}/#organization", "name": f["name"], "url": f["url"]}
    if f.get("legal_name"):
        o["legalName"] = f["legal_name"]
    if f.get("alternate_names"):
        o["alternateName"] = f["alternate_names"]
    for k, sk in (("logo", "logo"), ("description", "description"), ("telephone", "telephone"), ("email", "email"),
                  ("founded", "foundingDate"), ("price_range", "priceRange")):
        if f.get(k):
            o[sk] = f[k]
    if f.get("logo") and t != "Organization":
        o["image"] = f["logo"]
    a = f.get("address")
    if a:
        o["address"] = {"@type": "PostalAddress", **{sk: a[k] for k, sk in (("street", "streetAddress"),
                        ("city", "addressLocality"), ("region", "addressRegion"), ("postal_code", "postalCode"),
                        ("country", "addressCountry")) if a.get(k)}}
    if f.get("geo"):
        o["geo"] = {"@type": "GeoCoordinates", "latitude": f["geo"]["lat"], "longitude": f["geo"]["lng"]}
    if f.get("opening_hours"):
        o["openingHours"] = f["opening_hours"]
    if f.get("same_as"):
        o["sameAs"] = f["same_as"]
    if f.get("registration"):
        o["identifier"] = {"@type": "PropertyValue", "name": f["registration"]["name"], "value": f["registration"]["value"]}
    if f.get("areas_served"):
        o["areaServed"] = f["areas_served"]
    if f.get("languages"):
        o["knowsLanguage"] = f["languages"]
    if f.get("parent_organization"):
        o["parentOrganization"] = {"@type": "Organization", **f["parent_organization"]}
    return o


def website(f):
    base = f["url"].rstrip("/")
    w = {"@context": "https://schema.org", "@type": "WebSite", "@id": f"{base}/#website", "name": f["name"],
         "url": f["url"], "publisher": {"@id": f"{base}/#organization"}}
    if f.get("alternate_names"):
        w["alternateName"] = f["alternate_names"]
    if f.get("languages"):
        w["inLanguage"] = f["languages"]
    return w


def breadcrumb(items):
    """items: [(name, url), ...] from home to the current page."""
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def faq(pairs):
    """pairs: [(question, answer)] copied from the VISIBLE page text."""
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def article(a, org_url):
    base = org_url.rstrip("/")
    out = {"@context": "https://schema.org", "@type": a.get("type", "BlogPosting"), "headline": a["headline"][:110],
           "mainEntityOfPage": a["url"], "datePublished": a["date_published"],
           "dateModified": a.get("date_modified", a["date_published"]), "publisher": {"@id": f"{base}/#organization"}}
    if a.get("image"):
        out["image"] = a["image"]
    if a.get("author"):
        au = a["author"]
        out["author"] = {"@type": "Person", "name": au["name"], **({"url": au["url"]} if au.get("url") else {}),
                         **({"sameAs": au["same_as"]} if au.get("same_as") else {})}
    if a.get("language"):
        out["inLanguage"] = a["language"]
    return out


def script_tag(obj):
    body = json.dumps(obj, ensure_ascii=False, indent=2).replace("</", "<\\/")  # never close the script tag early
    return '<script type="application/ld+json">\n' + body + "\n</script>"
