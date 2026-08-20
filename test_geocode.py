"""The match guards are the only reason this geocoder beats a free one. Test them."""
from geocode import name_matches, city_for, BOUNDS, GENERIC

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
    assert city_for(["San Francisco", "San Francisco, CA", "New York, NY"]) == "San Francisco"
    assert city_for(["Foster City, CA", "Foster City, CA", "San Francisco"]) == "Foster City"
    assert city_for(["Remote"]) == "San Francisco"  # fall back rather than drop the company

def test_bounds_exclude_other_metros():
    def inside(lat, lng):
        return BOUNDS["lat"][0] <= lat <= BOUNDS["lat"][1] and BOUNDS["lng"][0] <= lng <= BOUNDS["lng"][1]
    assert inside(37.7749, -122.4194)   # SF
    assert inside(37.4419, -122.1430)   # Palo Alto
    assert not inside(40.7128, -74.0060)   # NYC
    assert not inside(34.0522, -118.2437)  # LA
    assert not inside(38.5816, -121.4944)  # Sacramento

def test_flags_coworking_addresses():
    assert GENERIC.search("WeWork Salesforce Tower")
    assert GENERIC.search("Regus - San Francisco")
    assert not GENERIC.search("Stripe, 510 Townsend Street")

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"ok  {name}")
    print("all passed")
