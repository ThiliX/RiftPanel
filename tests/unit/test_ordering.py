import random

import pytest

from riftpanel.core.domain.ordering import find_order_notes, sort_locators

CASES = {
    "natural": ["page1.jpg", "page2.jpg", "page3.jpg", "page10.jpg", "page11.jpg"],
    "several numbers": ["v1 ch2 p1.png", "v1 ch2 p10.png", "v1 ch10 p1.png", "v2 ch1 p1.png"],
    "mixed names": ["1.jpg", "02.jpg", "3.webp", "back.jpg", "credits.png"],
    "no numbers": ["alpha.jpg", "Beta.jpg", "gamma.jpg"],
    "nested": ["000.jpg", "ch1/1.jpg", "ch1/2.jpg", "ch2/1.jpg", "ch10/1.jpg"],
    "cover first": ["cover.jpg", "001.jpg", "002.jpg"],
    "same name elsewhere": ["a/1.jpg", "a/2.jpg", "b/1.jpg", "b/2.jpg"],
    "padding": ["p01.jpg", "p1.jpg", "p2.jpg"],
}


@pytest.mark.parametrize("expected", CASES.values(), ids=CASES.keys())
def test_order_never_depends_on_input_order(expected):
    for seed in range(20):
        shuffled = expected[:]
        random.Random(seed).shuffle(shuffled)
        assert sort_locators(shuffled) == expected


def test_unicode_digits_do_not_crash():
    assert len(sort_locators(["p².jpg", "p٣.jpg", "p1.jpg"])) == 3


def test_clean_order_has_no_notes():
    assert find_order_notes(["cover.jpg", "1.jpg", "2.jpg"]) == []


@pytest.mark.parametrize(
    "names, words",
    [
        (["p1.jpg", "p01.jpg"], "same page number"),
        (["a/1.jpg", "b/1.jpg"], "more than one folder"),
        (["1.jpg", "extra.jpg"], "no number"),
    ],
)
def test_ambiguities_are_explained(names, words):
    assert any(words in note for note in find_order_notes(names))
