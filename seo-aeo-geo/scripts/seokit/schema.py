"""Validate JSON-LD items against Google's structured-data requirements (rich results) and common-sense rules.

The rules follow Google Search Central's structured data documentation. They are a fast first pass; confirm with the
Rich Results Test (https://search.google.com/test/rich-results) before claiming a page is eligible.

Each issue: {"level": "error"|"warning", "type": T, "path": "offers.price", "message": "..."}
- error   = the item cannot produce its rich result (missing required property, wrong value)
- warning = recommended property missing or a value that weakens it
"""
import re

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")
CURRENCY = re.compile(r"^[A-Z]{3}$")
AVAILABILITY = {"InStock", "OutOfStock", "PreOrder", "BackOrder", "Discontinued", "InStoreOnly", "LimitedAvailability",
                "OnlineOnly", "PreSale", "SoldOut", "Reserved"}

# type -> (required, recommended, note). "a|b" = one of them is required.
RULES = {
    "Product": (["name", "offers|review|aggregateRating"],
                ["image", "description", "brand", "sku", "gtin|gtin8|gtin12|gtin13|gtin14|mpn"],
                "Product snippets / merchant listings"),
    "Offer": (["price|priceSpecification", "priceCurrency|priceSpecification"],
              ["availability", "url", "itemCondition", "hasMerchantReturnPolicy", "shippingDetails"], ""),
    "AggregateOffer": (["lowPrice", "priceCurrency"], ["highPrice", "offerCount"], ""),
    "AggregateRating": (["ratingValue", "ratingCount|reviewCount"], ["bestRating"], ""),
    "Review": (["author", "reviewRating|reviewBody"], ["datePublished"], ""),
    "Rating": (["ratingValue"], ["bestRating"], ""),
    "Organization": (["name"], ["url", "logo", "sameAs", "address|location", "telephone|contactPoint|email",
                                "description"], "Organization knowledge panel / logo"),
    "LocalBusiness": (["name", "address"], ["url", "telephone", "geo", "openingHoursSpecification|openingHours",
                                            "image", "priceRange"], "Local business"),
    "PostalAddress": ([], ["streetAddress", "addressLocality", "addressCountry", "postalCode"], ""),
    "WebSite": (["name", "url"], ["alternateName"], "Site name in results"),
    "BreadcrumbList": (["itemListElement"], [], "Breadcrumb"),
    "ListItem": (["position"], ["name|item"], ""),
    "Article": ([], ["headline", "image", "datePublished", "dateModified", "author"], "Article"),
    "FAQPage": (["mainEntity"], [], "FAQ (Google stopped showing FAQ rich results on 7 May 2026; the markup is "
                                      "harmless and other engines may read it)"),
    "Question": (["name", "acceptedAnswer|suggestedAnswer"], [], ""),
    "Answer": (["text"], [], ""),
    "Event": (["name", "startDate", "location"], ["endDate", "eventStatus", "image", "description", "offers",
                                                  "organizer", "eventAttendanceMode"], "Event"),
    "Recipe": (["name", "image"], ["recipeIngredient", "recipeInstructions", "totalTime", "author",
                                   "nutrition", "aggregateRating"], "Recipe"),
    "VideoObject": (["name", "thumbnailUrl", "uploadDate"], ["description", "duration", "contentUrl|embedUrl"], "Video"),
    "JobPosting": (["title", "description", "datePosted", "hiringOrganization", "jobLocation|applicantLocationRequirements"],
                   ["validThrough", "employmentType", "baseSalary", "identifier"], "Job posting"),
    "SoftwareApplication": (["name", "offers", "aggregateRating|review"], ["applicationCategory", "operatingSystem"],
                            "Software app rich result (needs real ratings; without them it still describes the app)"),
    "Course": (["name", "description"], ["provider", "offers", "hasCourseInstance"], "Course"),
    "ProfilePage": (["mainEntity"], ["dateCreated", "dateModified"], "Profile page"),
    "Person": (["name"], ["url", "sameAs", "jobTitle|description"], ""),
    "DiscussionForumPosting": (["author", "datePublished", "text|image|video"], ["headline", "url"], "Forum"),
    "QAPage": (["mainEntity"], [], "Q&A"),
    "HowTo": ([], [], "HowTo rich results were retired in 2023; the markup does no harm but earns nothing in Google"),
    "Dataset": (["name", "description"], ["license", "creator", "url"], "Dataset Search (no longer shown in Google Search)"),
    "MerchantReturnPolicy": (["applicableCountry", "returnPolicyCategory"], ["merchantReturnDays", "returnMethod",
                                                                             "returnFees"], ""),
    "OfferShippingDetails": (["shippingRate|doesNotShip", "shippingDestination"], ["deliveryTime"], ""),
    "ImageObject": (["url|contentUrl"], [], ""),
}
ALIASES = {
    "BlogPosting": "Article", "NewsArticle": "Article", "TechArticle": "Article", "Report": "Article",
    "ScholarlyArticle": "Article", "LiveBlogPosting": "Article",
    "Corporation": "Organization", "NGO": "Organization", "EducationalOrganization": "Organization",
    "GovernmentOrganization": "Organization", "OnlineStore": "Organization", "OnlineBusiness": "Organization",
    "MobileApplication": "SoftwareApplication", "WebApplication": "SoftwareApplication",
    "VideoGame": "SoftwareApplication", "ProductGroup": "Product", "IndividualProduct": "Product",
}
# schema.org LocalBusiness subtypes (explicit; "Service" and "*Service" product types are NOT businesses)
LOCAL_BUSINESS_TYPES = {
    "LocalBusiness", "AnimalShelter", "ArchiveOrganization", "AutomotiveBusiness", "AutoBodyShop", "AutoDealer",
    "AutoPartsStore", "AutoRental", "AutoRepair", "AutoWash", "GasStation", "MotorcycleDealer", "MotorcycleRepair",
    "ChildCare", "Dentist", "DryCleaningOrLaundry", "EmergencyService", "FireStation", "Hospital", "PoliceStation",
    "EmploymentAgency", "EntertainmentBusiness", "AmusementPark", "ArtGallery", "Casino", "ComedyClub", "MovieTheater",
    "NightClub", "FinancialService", "AccountingService", "AutomatedTeller", "BankOrCreditUnion", "InsuranceAgency",
    "FoodEstablishment", "Bakery", "BarOrPub", "Brewery", "CafeOrCoffeeShop", "Distillery", "FastFoodRestaurant",
    "IceCreamShop", "Restaurant", "Winery", "GovernmentOffice", "PostOffice", "HealthAndBeautyBusiness", "BeautySalon",
    "DaySpa", "HairSalon", "HealthClub", "NailSalon", "TattooParlor", "HomeAndConstructionBusiness", "Electrician",
    "GeneralContractor", "HVACBusiness", "HousePainter", "Locksmith", "MovingCompany", "Plumber", "RoofingContractor",
    "InternetCafe", "LegalService", "Attorney", "Notary", "Library", "LodgingBusiness", "BedAndBreakfast", "Campground",
    "Hostel", "Hotel", "Motel", "Resort", "MedicalBusiness", "MedicalClinic", "Optician", "Pharmacy", "Physician",
    "ProfessionalService", "RadioStation", "RealEstateAgent", "RecyclingCenter", "SelfStorage", "ShoppingCenter",
    "SportsActivityLocation", "Store", "BikeStore", "BookStore", "ClothingStore", "ComputerStore", "ConvenienceStore",
    "DepartmentStore", "ElectronicsStore", "Florist", "FurnitureStore", "GardenStore", "GroceryStore", "HardwareStore",
    "HobbyShop", "HomeGoodsStore", "JewelryStore", "LiquorStore", "MensClothingStore", "MobilePhoneStore",
    "MovieRentalStore", "MusicStore", "OfficeEquipmentStore", "OutletStore", "PawnShop", "PetStore", "ShoeStore",
    "SportingGoodsStore", "TireShop", "ToyStore", "WholesaleStore", "TelevisionStation", "TouristInformationCenter",
    "TravelAgency", "Dermatology", "DiagnosticLab", "VeterinaryCare"}
URL_PROPS = {"url", "logo", "image", "thumbnailUrl", "contentUrl", "embedUrl", "item", "sameAs", "mainEntityOfPage"}


def canonical_type(t):
    if t in RULES:
        return t
    if t in ALIASES:
        return ALIASES[t]
    if t in LOCAL_BUSINESS_TYPES:
        return "LocalBusiness"
    return None


def _types(item):
    t = item.get("@type")
    return [str(x).rsplit("/", 1)[-1] for x in (t if isinstance(t, list) else [t]) if x]


def _has(item, prop):
    for p in prop.split("|"):
        v = item.get(p)
        if v not in (None, "", [], {}):
            return True
    return False


def _strings(v):
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str)]
    if isinstance(v, dict):
        u = v.get("url") or v.get("@id") or v.get("contentUrl")
        return [u] if isinstance(u, str) else []
    return []


def validate_item(item, ctx_type=None):
    issues = []
    types = _types(item)
    for t in types:
        ct = canonical_type(t)
        if not ct:
            continue
        req, rec, _ = RULES[ct]
        for prop in req:
            if ct == "Product" and item.get("_nested_in_offer") and prop.startswith("offers"):
                continue  # a Product described inside an Offer (itemOffered) gets its offer from the parent
            if not _has(item, prop):
                issues.append({"level": "error", "type": t, "path": prop.replace("|", " or "),
                               "message": f"{t}: required property `{prop.replace('|', '` or `')}` is missing"})
        for prop in rec:
            if not _has(item, prop):
                issues.append({"level": "warning", "type": t, "path": prop.replace("|", " or "),
                               "message": f"{t}: recommended property `{prop.replace('|', '` or `')}` is missing"})
        issues += _value_checks(item, t, ct)
    return issues


def _value_checks(item, t, ct):
    out = []

    def err(path, msg, level="error"):
        out.append({"level": level, "type": t, "path": path, "message": f"{t}: {msg}"})

    for k in ("datePublished", "dateModified", "uploadDate", "startDate", "endDate", "datePosted", "validThrough",
              "priceValidUntil"):
        v = item.get(k)
        if isinstance(v, str) and v and not ISO_DATE.match(v.strip()):
            err(k, f"`{k}` is not an ISO 8601 date: {v[:40]!r}")
    for k in URL_PROPS:
        for s in _strings(item.get(k)):
            if s and not s.startswith(("http://", "https://", "#", "/")) and k != "sameAs":
                err(k, f"`{k}` should be an absolute URL: {s[:60]!r}", "warning")
            if s.startswith("http://"):
                err(k, f"`{k}` uses http://: {s[:80]}", "warning")
    if ct in ("Offer", "AggregateOffer"):
        for k in ("price", "lowPrice", "highPrice"):
            v = item.get(k)
            if v is None:
                continue
            sv = str(v).strip()
            if not re.match(r"^\d+(\.\d+)?$", sv):
                err(k, f"`{k}` must be a plain number without currency or thousands separators: {sv[:30]!r}")
            elif float(sv) <= 0 and k == "price":
                err(k, "`price` is 0: Google needs a real price above zero for merchant listings", "warning")
        cur = item.get("priceCurrency")
        if cur and not CURRENCY.match(str(cur)):
            err("priceCurrency", f"`priceCurrency` must be a 3-letter ISO 4217 code: {cur!r}")
        av = item.get("availability")
        if isinstance(av, str) and av.rsplit("/", 1)[-1] not in AVAILABILITY:
            err("availability", f"`availability` should be a schema.org value like https://schema.org/InStock: {av!r}")
    if ct in ("AggregateRating", "Rating"):
        try:
            val = float(str(item.get("ratingValue", "")).replace(",", "."))
            best = float(str(item.get("bestRating", 5)))
            worst = float(str(item.get("worstRating", 1)))
            if not worst <= val <= best:
                err("ratingValue", f"ratingValue {val} is outside {worst}–{best}")
        except ValueError:
            if item.get("ratingValue") is not None:
                err("ratingValue", f"ratingValue is not a number: {item.get('ratingValue')!r}")
        for k in ("ratingCount", "reviewCount"):
            v = item.get(k)
            if v is not None and str(v).strip() in ("0", "0.0"):
                err(k, f"`{k}` is 0: do not output a rating without real reviews")
    if ct == "Article":
        h = item.get("headline")
        if isinstance(h, str) and len(h) > 110:
            err("headline", f"headline is {len(h)} characters; keep it under 110", "warning")
        a = item.get("author")
        if isinstance(a, str):
            err("author", "`author` should be a Person or Organization object with name (and url), not a string", "warning")
    if ct == "BreadcrumbList":
        els = item.get("itemListElement") or []
        if isinstance(els, list):
            pos = [e.get("position") for e in els if isinstance(e, dict)]
            try:
                if [int(p) for p in pos] != list(range(1, len(pos) + 1)):
                    err("itemListElement", f"positions must run 1..n, found {pos}")
            except (TypeError, ValueError):
                err("itemListElement", f"positions must be integers, found {pos}")
    if ct == "FAQPage":
        me = item.get("mainEntity")
        qs = me if isinstance(me, list) else [me] if me else []
        if qs and not all(isinstance(q, dict) and "Question" in _types(q) for q in qs):
            err("mainEntity", "every mainEntity must be a Question")
    if ct in ("Organization", "LocalBusiness"):
        for s in _strings(item.get("sameAs")):
            if not s.startswith("https://"):
                err("sameAs", f"sameAs should be a full https profile URL: {s[:60]!r}", "warning")
        if item.get("aggregateRating") or item.get("review"):
            err("aggregateRating", "ratings about the business itself on its own site (self-serving reviews) are not "
                                   "eligible for review stars in Google", "warning")
    return out


def validate(items):
    """Validate every item; nested items are already flattened by page.parse_jsonld."""
    issues = []
    for it in items:
        issues += validate_item(it)
    # de-duplicate identical messages
    seen, uniq = set(), []
    for i in issues:
        key = (i["level"], i["message"])
        if key not in seen:
            seen.add(key)
            uniq.append(i)
    return uniq


def rich_result_types(items):
    """Which Google features the page's markup aims at (not a guarantee)."""
    feats = set()
    for it in items:
        for t in _types(it):
            ct = canonical_type(t)
            if ct and RULES[ct][2]:
                feats.add(RULES[ct][2].split(" (")[0])
    return sorted(feats)
