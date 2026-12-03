import hashlib

from riftpanel.core.domain.arrangement import PageArrangement
from riftpanel.core.domain.extras import AD, LOGO, REPEAT, PageFacts, find_back, find_extras
from riftpanel.core.domain.models import Page


def page(n, name=None, size=(100, 150), checksum=None):
    return Page(f"c/{name or f'{n:02}.jpg'}", *size, 10, auto_order=n, checksum=checksum or f"c{n}")


PAGES = [page(n) for n in range(10)]


def reasons(pages, text=None):
    return {e.locator.split("/")[1]: e.reason for e in find_extras(pages, {k: PageFacts(tuple(v)) for k, v in (text or {}).items()})}


def test_story_pages_stay():
    text = {"c/03.jpg": ["WE MAY", "NOT DISCOVER THIS.", "CELEBRATE!"],
            "c/04.jpg": ["Writer: JANE DOE Art: AL FOX", "Editor: KAY LEE", "ON SALE NOW"]}
    assert reasons(PAGES) == {}
    assert "04.jpg" not in reasons(PAGES, text)
    assert "03.jpg" not in reasons(PAGES, {"c/03.jpg": text["c/03.jpg"][:1]})


def test_ads_and_pages_beside_them():
    text = {"c/00.jpg": ["ON SALE NOW", "A NEW LIMITED SERIES"],  # the cover is never suggested
            "c/05.jpg": ["A new 6-issue limited series", "Written by JANE DOE", "ON SALE NOW!"],
            "c/06.jpg": ["#DCPRIDE"], "c/08.jpg": ["#DCPRIDE"]}
    assert reasons(PAGES, text) == {"05.jpg": AD, "06.jpg": AD}


def test_logos_and_repeats():
    pages = PAGES + [page(10, "img_026_zWater.jpg"), page(11, "zzz.jpg"), page(12, "again.jpg", checksum="c3")]
    assert reasons(pages) == {"img_026_zWater.jpg": LOGO, "zzz.jpg": LOGO, "again.jpg": REPEAT}
    assert reasons(PAGES + [page(10, "end.jpg", (240, 200))]) == {"end.jpg": LOGO}
    assert reasons(PAGES + [page(10, "end.jpg", (200, 150))]) == {}  # a two-page picture
    assert reasons([page(0, "zoo.jpg"), page(1, "zone.jpg"), page(2, "zebra.jpg")]) == {}


def test_a_wild_guess_is_dropped():
    assert reasons(PAGES, {p.locator: ["ON SALE NOW", "limited series"] for p in PAGES}) == {}


def test_leaving_several_out_is_one_undo():
    a = PageArrangement(PAGES)
    assert a.remove_sources({0, 4, 5}) and len(a.items) == 7 and a.cover == 0
    assert a.undo() and len(a.items) == 10
    assert not a.remove_sources(set(range(10)))


def test_a_picture_ending_several_issues_is_a_logo():
    pages = [Page(f"{issue}/p{n}.jpg", 100, 150, 10, auto_order=issue * 9 + n, checksum=f"{issue}{n}")
             for issue in range(3) for n in range(9)]
    facts = {p.locator: PageFacts((), int(hashlib.sha256(p.locator.encode()).hexdigest(), 16)) for p in pages}
    assert find_extras(pages, facts) == []
    for issue in range(3):
        facts[f"{issue}/p8.jpg"] = PageFacts((), (2**256 - 1) ^ issue)
    assert {e.locator: e.reason for e in find_extras(pages, facts)} == {f"{i}/p8.jpg": LOGO for i in range(3)}


def test_back_cover_is_only_a_real_one():
    assert find_back(PAGES, {}) == ""
    assert find_back(PAGES, {"c/09.jpg": PageFacts(("ISBN 978-1",))}) == "c/09.jpg"
    assert find_back(PAGES + [page(10, "Back Cover.jpg"), page(11, "zz.jpg")], {}) == "c/Back Cover.jpg"
    assert find_back(PAGES + [page(10, "backyard.jpg")], {}) == ""
