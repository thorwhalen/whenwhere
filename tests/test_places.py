"""whenwhere.places: one place under its names, and the airports that serve it."""

from whenwhere.places import AIRPORT_WORDS, airport_codes, airport_terms, fold, same_place


def test_a_place_is_found_under_its_local_name_and_without_accents():
    assert "munich" in same_place("MÜNCHEN") and "zurich" in same_place("Zürich")
    assert same_place("Nowhere Special") == {"nowhere special"}
    assert fold("  Ciudad  de  México ") == "ciudad de mexico"


def test_airports_are_found_by_city_by_local_name_and_by_their_own_name():
    assert airport_codes("Munich") == airport_codes("München") == ("MUC",)
    assert set(airport_codes("Milan")) >= {"MXP", "LIN"}          # neither municipality is Milan
    assert "VCE" in airport_codes("Venezia") and "CDG" in airport_codes("Paris")
    assert airport_codes("Kyoto") == ()                           # no airport of its own


def test_a_country_keeps_same_named_cities_apart():
    assert "RMA" in airport_codes("Rome") and "RMA" not in airport_codes("Rome", country="it")


def test_airport_terms_put_the_codes_first():
    terms = airport_terms("Munich")
    assert terms[0] == "MUC" and set(terms[1:]) == AIRPORT_WORDS and "flughafen" in terms
