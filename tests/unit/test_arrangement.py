import pytest

from riftpanel.core.application.services.import_service import ImportService
from riftpanel.core.domain.arrangement import PageArrangement
from riftpanel.core.domain.enums import SourceType
from riftpanel.core.domain.metadata import suggest_details
from riftpanel.core.domain.models import Comic, ComicDetails, Page

PAGES = tuple(Page(f"{n}.png", 60, 90, 1) for n in range(5))


def order(a):
    return [i.source for i in a.items]


@pytest.mark.parametrize(
    "start, end, expected",
    [(0, 4, [1, 2, 3, 4, 0]), (4, 0, [4, 0, 1, 2, 3]), (1, 3, [0, 2, 3, 1, 4]), (2, 99, [0, 1, 3, 4, 2])],
)
def test_move(start, end, expected):
    a = PageArrangement(PAGES)
    assert a.move(start, end) and order(a) == expected
    assert not a.is_automatic_order
    assert a.undo() and order(a) == [0, 1, 2, 3, 4] and not a.is_changed


def test_invalid_or_empty_changes_leave_no_undo_step():
    a = PageArrangement(PAGES)
    assert not (a.move(9, 0) or a.move(2, 2) or a.remove(-1) or a.rotate(0, 45) or a.set_cover(7))
    assert not (a.set_cover(0) or a.reset_order() or a.can_undo or a.undo())
    with pytest.raises(ValueError):
        PageArrangement([])


def test_cover_follows_its_page_and_survives_removal():
    a = PageArrangement(PAGES)
    a.set_cover(2)
    a.move(2, 0)
    assert a.cover == 0
    a.remove(0)
    assert order(a) == [0, 1, 3, 4] and a.cover == 0
    a.undo()
    assert a.items[a.cover].source == 2


def test_last_page_stays():
    a = PageArrangement(PAGES[:1])
    assert not a.remove(0)


def test_rotation_changes_shape_and_reset_restores_removed_pages():
    a = PageArrangement(PAGES)
    a.rotate(1)
    assert a.page(1).rotation == 90 and a.page(1).aspect == 1.5
    a.remove(4)
    a.move(0, 3)
    a.reset_order()
    assert order(a) == [0, 1, 2, 3, 4] and a.page(1).rotation == 90
    for _ in range(3):
        a.rotate(1)
    assert not a.is_changed


def test_confirm_applies_edits_and_locks_the_order():
    comic = Comic(ComicDetails("Old"), SourceType.FOLDER, "x", PAGES)
    a = PageArrangement(PAGES)
    a.move(0, 4)
    a.set_cover(1)
    result = ImportService.confirm(comic, a, ComicDetails("  New ", series="S"))
    assert result.title == "New" and result.details.series == "S"
    assert [p.locator for p in result.pages] == ["1.png", "2.png", "3.png", "4.png", "0.png"]
    assert result.cover_index == 1 and result.order_confirmed
    assert ImportService.confirm(comic, a, ComicDetails("  ")).title == "Old"


@pytest.mark.parametrize(
    "name, series, issue, volume",
    [
        ("Star Road #12 (2019)", "Star Road", "12", ""),
        ("Star_Road_007", "Star Road", "7", ""),
        ("Star Road v02 #003", "Star Road", "3", "2"),
        ("Star Road Vol. 4", "Star Road", "", "4"),
        ("Area 51", "", "", ""),
        ("Star Road 2099", "", "", ""),
        ("My Comic", "", "", ""),
    ],
)
def test_details_suggested_from_name(name, series, issue, volume):
    d = suggest_details(name)
    assert (d.series, d.issue_number, d.volume) == (series, issue, volume)
    assert d.title == name.replace("_", " ")


def test_blank_name():
    assert suggest_details("_").title == "Untitled comic"
