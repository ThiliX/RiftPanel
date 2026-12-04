"""Find it elsewhere: legal places to borrow, read or buy a comic."""

from urllib.parse import parse_qs, urlsplit

from riftpanel.core.domain.elsewhere import BORROW, READ, SHOP, places, search_words


def test_search_words_are_tidied():
    assert search_words("Batman - Fortnite - Zero Point 5 (2021) (Digital) (Zone-Empire)") == ("Batman - Fortnite - Zero Point", "5")
    assert search_words("saga_001 [c2c]") == ("saga", "1")
    assert search_words("Anything", series="Saga", issue="#007") == ("Saga", "7")
    assert search_words("Year 2000") == ("Year", "2000")  # a number at the end is read as the issue
    assert search_words("   ") == ("", "")


def test_borrow_read_and_shop_links():
    found = places("Saga 1")
    groups = {p.group for p in found}
    assert groups == {BORROW, READ, SHOP}
    for place in found:
        assert place.url.startswith("https://")
    libby = next(p for p in found if p.name.startswith("Libby"))
    assert parse_qs(urlsplit(libby.url).query)["q"] == ["Saga"]
    kindle = next(p for p in found if p.name.startswith("Kindle"))
    assert parse_qs(urlsplit(kindle.url).query)["k"] == ["Saga 1"]  # issue number for buying
    assert not any("Marvel" in p.name or "DC" in p.name for p in found)


def test_the_publishers_own_service_when_it_is_clear():
    assert any(p.name == "DC Universe Infinite" for p in places("Batman - Fortnite - Zero Point 5"))
    assert any(p.name == "Marvel Unlimited" for p in places("Fortnite X Marvel: Zero War #2"))
    assert any(p.name == "Marvel Unlimited" for p in places("Amazing Fantasy 15", publisher="Marvel"))
    assert not any(p.name == "Marvel Unlimited" for p in places("Batman 1"))


def test_nothing_unsafe_reaches_the_address():
    found = places('Hero & "Friends"?<script>#1')
    for place in found:
        assert "<" not in place.url and '"' not in place.url and " " not in place.url
    assert places("") == []
