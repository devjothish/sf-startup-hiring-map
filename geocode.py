"""Resolve each company to an office coordinate via Google Places Text Search.

Free geocoders match on string similarity alone, which is how "Zip" became a
hair salon and "Faire" became "Frenzy Faire". Places searches business POIs,
but it still guesses when a company has no mappable office, so every result
is name-checked and bounds-checked before it earns a pin.

Results are cached in data/geocoded.json; re-runs only query new companies.
"""
import json, os, re, sys, time, urllib.request, urllib.error
from collections import Counter
from pathlib import Path

DATA = Path(__file__).parent / "data"
ENDPOINT = "https://places.googleapis.com/v1/places:searchText"
FIELDS = "places.displayName,places.formattedAddress,places.location,places.types,places.businessStatus"

# Bay Area bounding box. A pin outside this is a wrong-city match, not an office.
BOUNDS = dict(lat=(37.20, 38.10), lng=(-122.60, -121.75))
BIAS = {"circle": {"center": {"latitude": 37.7749, "longitude": -122.4194}, "radius": 50000.0}}


CITIES = ["San Francisco", "Palo Alto", "Mountain View", "Oakland", "Berkeley", "San Mateo",
          "Menlo Park", "Sunnyvale", "Redwood City", "Santa Clara", "San Jose", "Cupertino",
          "Foster City", "South San Francisco", "Emeryville", "Burlingame", "Alameda"]

# Places returns a WeWork or a mail drop for startups with no real listing.
# Real buildings, wrong answer, so flag them rather than trust them.
GENERIC = re.compile(r"wework|regus|coworking|virtual office|mailbox|post office|ups store", re.I)


# Words that carry no identity, so they must not count for or against a match.
FILLER = {"inc", "llc", "ltd", "corp", "corporation", "co", "company", "holdings",
          "headquarters", "hq", "office", "offices", "the", "and", "ai", "io", "labs",
          "lab", "technologies", "technology", "tech", "inc.", "usa", "us"}
FILLER |= {w.lower() for city in CITIES for w in city.split()}


def tokens(s):
    return {t for t in re.split(r"[^a-z0-9]+", (s or "").lower()) if t}


def core(s):
    """Identity words only. 'Scale AI Headquarters' and 'Scale' are the same company."""
    t = tokens(s)
    return (t - FILLER) or t


def name_matches(company, display):
    """Score a Places result against the company name.

    Character-level similarity is what makes free geocoders return a hair salon
    for "Zip": "zip" is a substring of "zipzaphair". Comparing identity *words*
    and rejecting on leftover words is what actually separates the two.
    """
    c, d = core(company), core(display)
    if not c or not d:
        return 0.0
    if c == d:
        return 1.0
    if c < d:
        # Every company word is present, but the listing names something more.
        # "Frenzy Faire" is not "Faire". Extra identity words mean a different business.
        return 0.4
    return 0.0


def city_for(location_strings):
    """A company's city is whichever one its postings name most often."""
    counts = Counter()
    for loc in location_strings:
        for city in CITIES:
            if re.search(re.escape(city), loc, re.I):
                counts[city] += 1
    return counts.most_common(1)[0][0] if counts else "San Francisco"


def search(query, key):
    body = json.dumps({"textQuery": query, "locationBias": BIAS, "maxResultCount": 3}).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body,
        headers={"Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS},
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r).get("places", [])


def resolve(company, city, key):
    query = f"{company}, {city}, CA"
    try:
        places = search(query, key)
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:300]
        if e.code in (401, 403):
            sys.exit(f"Places API rejected the key ({e.code}): {detail}")
        return {"status": "error", "query": query, "detail": detail}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {"status": "error", "query": query, "detail": str(e)}

    for p in places:
        display = (p.get("displayName") or {}).get("text", "")
        loc = p.get("location") or {}
        lat, lng = loc.get("latitude"), loc.get("longitude")
        if lat is None or lng is None:
            continue
        if not (BOUNDS["lat"][0] <= lat <= BOUNDS["lat"][1] and BOUNDS["lng"][0] <= lng <= BOUNDS["lng"][1]):
            continue
        score = name_matches(company, display)
        if score < 0.6:
            continue
        return {
            "status": "ok", "lat": lat, "lng": lng,
            "address": p.get("formattedAddress"), "display_name": display,
            "confidence": round(score, 2), "query": query,
            "generic_office": bool(GENERIC.search(display) or GENERIC.search(p.get("formattedAddress") or "")),
        }
    return {"status": "no_match", "query": query,
            "candidates": [(p.get("displayName") or {}).get("text") for p in places]}


def main():
    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        sys.exit("set GOOGLE_MAPS_API_KEY (Places API New must be enabled on the project)")

    jobs = json.loads((DATA / "jobs-bay.json").read_text())
    by_company = {}
    for j in jobs:
        by_company.setdefault(j["company"], []).append(j["location"])

    out_path = DATA / "geocoded.json"
    cache = json.loads(out_path.read_text()) if out_path.exists() else {}

    todo = [c for c in by_company if c not in cache]
    print(f"{len(cache)} cached, resolving {len(todo)} companies...", file=sys.stderr)

    for i, company in enumerate(todo, 1):
        cache[company] = resolve(company, city_for(by_company[company]), key)
        if i % 25 == 0 or i == len(todo):
            out_path.write_text(json.dumps(cache, indent=1))  # checkpoint so a crash costs nothing
            print(f"  {i}/{len(todo)}", file=sys.stderr)
        time.sleep(0.05)

    out_path.write_text(json.dumps(cache, indent=1))
    ok = [v for v in cache.values() if v.get("status") == "ok"]
    generic = sum(1 for v in ok if v.get("generic_office"))
    print(f"\n{len(ok)}/{len(cache)} resolved ({len(ok)/len(cache):.0%})", file=sys.stderr)
    print(f"  no match: {sum(1 for v in cache.values() if v.get('status') == 'no_match')}", file=sys.stderr)
    print(f"  errors:   {sum(1 for v in cache.values() if v.get('status') == 'error')}", file=sys.stderr)
    print(f"  flagged as coworking/generic: {generic}", file=sys.stderr)


if __name__ == "__main__":
    main()
