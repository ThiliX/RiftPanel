import pytest

from riftpanel.core.domain.enums import PageMode, ReadingDirection
from riftpanel.core.domain.spread_calculator import SpreadCalculator

N = None
RTL = ReadingDirection.RIGHT_TO_LEFT


def layout(count, **kw):
    return [(s.left, s.right) for s in SpreadCalculator(count, **kw).spreads]


@pytest.mark.parametrize(
    "count, cover_alone, expected",
    [
        (0, True, []),
        (1, True, [(N, 0)]),
        (2, True, [(N, 0), (1, N)]),
        (3, True, [(N, 0), (1, 2)]),
        (4, True, [(N, 0), (1, 2), (3, N)]),
        (5, True, [(N, 0), (1, 2), (3, 4)]),
        (1, False, [(N, 0)]),
        (2, False, [(0, 1)]),
        (3, False, [(0, 1), (2, N)]),
        (4, False, [(0, 1), (2, 3)]),
    ],
)
def test_double_spreads_both_directions(count, cover_alone, expected):
    assert layout(count, cover_alone=cover_alone) == expected
    mirrored = [(right, left) for left, right in expected]
    assert layout(count, cover_alone=cover_alone, direction=RTL) == mirrored


def test_single_mode():
    assert layout(3, mode=PageMode.SINGLE) == [(N, 0), (N, 1), (N, 2)]
    assert layout(2, mode=PageMode.SINGLE, direction=RTL) == [(0, N), (1, N)]


@pytest.mark.parametrize("mode", PageMode)
@pytest.mark.parametrize("direction", ReadingDirection)
@pytest.mark.parametrize("cover_alone", [True, False])
@pytest.mark.parametrize("count", range(1, 12))
def test_every_page_appears_once_in_order(count, cover_alone, direction, mode):
    calc = SpreadCalculator(count, mode, direction, cover_alone)
    assert [p for s in calc.spreads for p in s.pages] == list(range(count))
    for page in range(count):
        assert page in calc.spread(calc.spread_for_page(page)).pages


def test_out_of_range():
    calc = SpreadCalculator(5)
    assert calc.spread(-1) is None and calc.spread(3) is None
    assert calc.spread_for_page(99) == 2 and calc.spread_for_page(-4) == 0
    assert SpreadCalculator(0).spread_for_page(0) == 0
    with pytest.raises(ValueError):
        SpreadCalculator(-1)
