"""Hub definitions. Adding a city means adding an entry here, not editing the scripts."""
import re
from pathlib import Path

SEEDS = Path(__file__).parent / "seeds"

HUBS = {
    "sf": {
        "name": "San Francisco Bay Area",
        "short": "SF Bay Area",
        "blurb": "Startups hiring across the Bay Area",
        "cities": ["San Francisco", "SF Bay", "Bay Area", "Palo Alto", "Mountain View",
                   "Oakland", "Berkeley", "San Mateo", "Menlo Park", "Sunnyvale",
                   "Redwood City", "Santa Clara", "San Jose", "Cupertino", "Foster City",
                   "South San Francisco", "Emeryville", "Burlingame", "Alameda"],
        # Extra location strings that mean this hub but name no city.
        "aliases": [r"US-SF\b", r"\bSFO\b"],
        "bounds": {"lat": (37.20, 38.10), "lng": (-122.60, -121.75)},
        "center": (37.7749, -122.4194),
        "default_city": "San Francisco",
        "state": "CA",
        # YC alone carries the Bay Area: 806 of 1,488 YC companies hiring are here.
        "seeds": ["yc"],
    },
    "atl": {
        "name": "Atlanta",
        "short": "Atlanta",
        "blurb": "Startups hiring across metro Atlanta",
        "cities": ["Atlanta", "Alpharetta", "Sandy Springs", "Marietta", "Dunwoody",
                   "Roswell", "Kennesaw", "Norcross", "Peachtree Corners", "Johns Creek",
                   "Smyrna", "Buckhead", "Midtown Atlanta", "Duluth, GA", "Decatur, GA",
                   "Chamblee", "Brookhaven", "Vinings", "Douglasville", "Lawrenceville"],
        "aliases": [r"US-Atlanta", r"US-Georgia", r",\s*GA\b", r"\bGA,\s*(USA?|United States)",
                    r"Georgia,\s*(USA?|United States)"],
        "bounds": {"lat": (33.30, 34.30), "lng": (-84.90, -83.85)},
        "center": (33.7590, -84.3880),
        # ", GA" also catches Savannah and Augusta, 200 miles away. Not this hub.
        "exclude": [r"Savannah", r"Augusta", r"Athens,\s*GA", r"Macon", r"Columbus,\s*GA",
                    r"Valdosta", r"Albany,\s*GA"],
        "default_city": "Atlanta",
        "state": "GA",
        # Only 11 YC companies hire in Atlanta, so YC cannot carry this hub alone.
        # seeds/atlanta-tech.txt is a hand-kept list of the local scene.
        "seeds": ["yc", "atlanta-tech"],
    },
}


def pattern(hub):
    """Location strings that place a role in this hub."""
    parts = [re.escape(c) for c in HUBS[hub]["cities"]] + HUBS[hub]["aliases"]
    return re.compile("|".join(parts), re.I)


def _exclude(hub):
    ex = HUBS[hub].get("exclude")
    return re.compile("|".join(ex), re.I) if ex else None


def here(hub, location):
    """True when this location string belongs to the hub and no other metro claims it."""
    if not pattern(hub).search(location or ""):
        return False
    bad = _exclude(hub)
    if not bad or not bad.search(location):
        return True
    # A multi-city posting that names Atlanta AND Savannah still counts for Atlanta.
    named = [c for c in HUBS[hub]["cities"] if re.search(re.escape(c), location, re.I)]
    return bool(named)


def in_bounds(hub, lat, lng):
    b = HUBS[hub]["bounds"]
    return b["lat"][0] <= lat <= b["lat"][1] and b["lng"][0] <= lng <= b["lng"][1]


def extra_seeds(hub):
    """Non-YC seeds for this hub.

    One per line as `token | Display Name | what they do`. Name and blurb are
    optional: these companies are not in the YC directory, so nothing else
    supplies them.
    """
    out = []
    for seed in HUBS[hub]["seeds"]:
        if seed == "yc":
            continue
        path = SEEDS / f"{seed}.txt"
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            line = line.split("#")[0].strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split("|")]
            out.append({"slug": parts[0],
                        "name": parts[1] if len(parts) > 1 and parts[1] else None,
                        "one_liner": parts[2] if len(parts) > 2 and parts[2] else None})
    return out


REMOTE = re.compile(r"\bremote\b|\banywhere\b|\bdistributed\b|work from home", re.I)


def is_remote(location):
    return bool(REMOTE.search(location or ""))


def hq_in(hub, board):
    """Is this company headquartered in the hub?

    Two signals: it came off the hub's own seed list, or YC records its location
    there. Needed because Atlanta companies post roles as "Remote - US" rather
    than naming the city, so posting text alone loses Calendly, Salesloft and
    Roadie - exactly the companies the map exists to show.
    """
    if board.get("source") == f"{hub}-seed":
        return True
    return here(hub, board.get("yc_locations") or "")


def role_in(hub, board, location):
    """A role belongs to a hub if it names the place, or if it is a remote role
    at a company based there. Returns (belongs, is_remote)."""
    if here(hub, location):
        return True, is_remote(location)
    if is_remote(location) and hq_in(hub, board):
        return True, True
    return False, False
