"""The match guards are the only reason this geocoder beats a free one. Test them."""
from geocode import name_matches, city_for, GENERIC
from hubs import in_bounds, here, hq_in, role_in

def test_rejects_the_nominatim_failures():
    # Real wrong answers a name-similarity geocoder returned for these companies.
    assert name_matches("Zip", "Zip Zap Hair") < 0.6
    assert name_matches("Faire", "Frenzy Faire") < 0.6
    assert name_matches("Apollo.io", "Apollo Street") < 0.6

def test_rejects_extra_identity_words():
    # A listing naming something the company doesn't is a different business.
    assert name_matches("Zip", "Zip Zap Hair") < 0.6
    assert name_matches("Ramp", "Ramp Bar and Grill") < 0.6
    assert name_matches("Anthropic", "Anthropic Cafe Downstairs") < 0.6

def test_ignores_filler_and_city_words():
    assert name_matches("Scale AI", "Scale") == 1.0
    assert name_matches("Stripe", "Stripe San Francisco Office") == 1.0
    assert name_matches("Vanta", "Vanta, Inc.") == 1.0

def test_accepts_real_offices():
    assert name_matches("Stripe", "Stripe") == 1.0
    assert name_matches("Scale AI", "Scale AI Headquarters") == 1.0
    assert name_matches("Apollo.io", "Apollo.io") == 1.0
    assert name_matches("Human Interest", "Human Interest Inc.") == 1.0

def test_city_comes_from_the_most_common_posting_location():
    assert city_for("sf", ["San Francisco", "San Francisco, CA", "New York, NY"]) == "San Francisco"
    assert city_for("sf", ["Foster City, CA", "Foster City, CA", "San Francisco"]) == "Foster City"
    assert city_for("atl", ["Alpharetta, GA", "Alpharetta, GA", "Atlanta"]) == "Alpharetta"
    # An all-remote company names no city, so fall back rather than drop it.
    assert city_for("sf", ["Remote"]) == "San Francisco"
    assert city_for("atl", ["Remote - US"]) == "Atlanta"

def test_bounds_exclude_other_metros():
    assert in_bounds("sf", 37.7749, -122.4194)   # SF
    assert in_bounds("sf", 37.4419, -122.1430)   # Palo Alto
    assert not in_bounds("sf", 40.7128, -74.0060)   # NYC
    assert not in_bounds("sf", 34.0522, -118.2437)  # LA
    assert not in_bounds("sf", 38.5816, -121.4944)  # Sacramento
    assert in_bounds("atl", 33.7490, -84.3880)   # Atlanta
    assert in_bounds("atl", 34.0754, -84.2941)   # Alpharetta
    assert not in_bounds("atl", 32.0809, -81.0912)  # Savannah
    assert not in_bounds("atl", 41.7151, 44.8271)   # Tbilisi, also "Georgia"
    # The two hubs must not claim each other.
    assert not in_bounds("atl", 37.7749, -122.4194)
    assert not in_bounds("sf", 33.7490, -84.3880)

def test_hub_location_matching():
    assert here("atl", "Atlanta, GA")
    assert here("atl", "Alpharetta, GA, USA")
    assert not here("atl", "Tbilisi, Georgia")      # country, not state
    assert not here("atl", "Savannah, GA")          # wrong Georgia metro
    assert here("atl", "Atlanta, GA; Savannah, GA")  # names Atlanta too
    assert not here("sf", "Atlanta, GA")

def test_remote_roles_count_only_for_companies_based_in_the_hub():
    # Atlanta companies post "Remote - US" far more than they post "Atlanta, GA".
    atl_co = {"source": "atl-seed", "yc_locations": None}
    sf_co = {"source": "yc", "yc_locations": "San Francisco, CA, USA"}
    assert hq_in("atl", atl_co) and not hq_in("sf", atl_co)
    assert role_in("atl", atl_co, "Remote - US") == (True, True)
    # The same posting from an SF company is not an Atlanta job.
    assert role_in("atl", sf_co, "Remote - US") == (False, False)
    assert role_in("sf", sf_co, "Remote - US") == (True, True)
    # An explicit city always counts, whoever posted it.
    assert role_in("atl", sf_co, "Atlanta, GA") == (True, False)

def test_flags_coworking_addresses():
    assert GENERIC.search("WeWork Salesforce Tower")
    assert GENERIC.search("Regus - San Francisco")
    assert not GENERIC.search("Stripe, 510 Townsend Street")

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"ok  {name}")
    print("all passed")
