from riftpanel.core.domain.books import find_books, join_location, separate, split_location
from riftpanel.core.domain.enums import SourceType
from riftpanel.core.domain.models import Comic, ComicDetails, Page


def pages(**folders):
    names = [f"{folder}/{n:02}.jpg" for folder, count in folders.items() for n in range(count)]
    return tuple(Page(name.replace("__", " "), 100, 150, 10, auto_order=i) for i, name in enumerate(names))


def names(found):
    return [book.name for book in find_books(found)]


def test_finds_books_in_natural_order():
    found = pages(**{"Set/Bat 002 (2021)": 20, "Set/Bat 010": 20, "Set/Bat 001": 20})
    assert names(found) == ["Bat 001", "Bat 002 (2021)", "Bat 010"]
    assert sum(len(b.locators) for b in find_books(found)) == 60


def test_one_book_stays_whole():
    assert names(pages(a=30)) == []
    assert names(pages(**{"Book/Chapter 1": 20, "Book/Chapter 2": 20})) == []
    assert names(pages(**{"Book/covers": 20, "Book/pages": 20})) == []
    assert names(pages(**{"a": 20, "b": 3})) == []


def test_small_folders_stay_with_a_book():
    found = find_books(pages(**{"Bat 001": 20, "Bat 001 extras": 3, "Bat 002": 20, "Bat 002/covers": 3}))
    assert [len(b.locators) for b in found] == [23, 23]


def test_nested_volumes():
    found = pages(**{"S/Vol 1/Bat 001": 9, "S/Vol 1/Bat 002": 9, "S/Vol 2": 9})
    assert names(found) == ["Bat 001", "Bat 002", "Vol 2"]


def test_separate_keeps_choices():
    every = pages(**{"Bat 001 (2021) (Zone)": 10, "Bat 002 (2021) (Zone)": 10})
    comic = Comic(ComicDetails("All Bat"), SourceType.ARCHIVE, "C:/b.zip", every[1:10][::-1] + every[10:], every[:1], 12)
    one, two = separate(comic, find_books(every))
    assert (one.title, one.details.series, one.details.issue_number) == ("Bat 1", "Bat", "1")
    assert one.pages == every[1:10][::-1] and one.excluded == every[:1]
    assert two.cover_index == 3 and two.source_location == "C:/b.zip|Bat 002 (2021) (Zone)"
    assert split_location(two.source_location) == ("C:/b.zip", "Bat 002 (2021) (Zone)")
    assert join_location("C:/b.zip", "") == "C:/b.zip"


def test_plain_folder_names():
    every = pages(**{"Issue 1": 10, "Issue 2": 10})
    books = separate(Comic(ComicDetails("My Set"), SourceType.FOLDER, "C:/s", every), find_books(every))
    assert [(b.title, b.details.series, b.details.issue_number) for b in books] == [
        ("Issue 1", "My Set", "1"), ("Issue 2", "My Set", "2")]
    every = pages(**{"1": 10, "2": 10})
    books = separate(Comic(ComicDetails("My Set"), SourceType.FOLDER, "C:/s", every), find_books(every))
    assert [b.title for b in books] == ["My Set 1", "My Set 2"]
