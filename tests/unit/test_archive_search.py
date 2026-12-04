"""The wider Internet Archive search, and the copyright checks every result must pass.

The records below are shaped like real Internet Archive answers, including the kind of
self-uploaded items that claim a false date or licence."""

import datetime
import zipfile
from urllib.parse import parse_qs, urlsplit

import pytest
from test_discover import FakeInternet, picture

from riftpanel.core.application.services.discover_service import DiscoverService
from riftpanel.core.domain.discover import archive_listing, archive_query, person, public_domain_until
from riftpanel.core.domain.exceptions import RiftPanelError

YEAR = 2026
LIBRARY_SCAN = {
    "identifier": "cartoonsbymccutc00mccu_0", "title": "Cartoons by McCutcheon : a selection of one hundred drawings",
    "creator": "McCutcheon, John T. (John Tinney), 1870-1949, artist", "date": "1903", "mediatype": "texts",
    "collection": ["getty", "americana", "fav-someone"], "scanningcenter": "santamonica",
    "contributor": "Getty Research Institute", "sponsor": "Getty Research Institute",
}


def changed(**fields):
    record = {**LIBRARY_SCAN, **fields}
    return {k: v for k, v in record.items() if v is not None}


def test_a_library_scan_passes():
    listing = archive_listing(LIBRARY_SCAN, YEAR)
    assert listing is not None
    assert listing.key == "ia-cartoonsbymccutc00mccu_0" and listing.year == 1903
    assert listing.title == "Cartoons by McCutcheon : a selection of one hundred drawings"
    assert listing.creator == "John T. McCutcheon"
    assert "public domain in the United States" in listing.rights and "Getty Research Institute" in listing.rights
    assert listing.worldwide and "died in 1949" in listing.rights  # 77 years ago
    assert listing.extra == {"identifier": "cartoonsbymccutc00mccu_0", "found": "search"}


@pytest.mark.parametrize("why, record", [
    # Real self-uploads: "Spawn Issue 1 to 99" dated 1930, "Complete Fables" with a public domain mark.
    ("self-uploaded", changed(collection=["comics_inbox", "comics", "folkscanomy"], scanningcenter=None,
                              contributor=None, sponsor=None, title="Spawn Issue 1 to 99", date="1930-01-01")),
    ("no scanning centre", changed(scanningcenter=None)),
    ("no library named", changed(contributor=None, sponsor=None)),
    ("lending only", changed(collection=["inlibrary", "printdisabled"])),
    ("restricted", changed(**{"access-restricted-item": "true"})),
    ("marked as protected", changed(**{"possible-copyright-status": "IN_COPYRIGHT"})),
    ("too new", changed(date="1931")),
    ("one date too new", changed(date="1903", year="1954")),
    ("a later year in the title", changed(title="Cartoons of 1945")),
    ("born after it was published", changed(creator="Someone, 1910-1980")),
    ("no date", changed(date=None)),
    ("not a book", changed(mediatype="movies")),
    ("odd identifier", changed(identifier="../x")),
    ("no title", changed(title="")),
    ("a book about cartoons", changed(title="Catalogue of prints and drawings in the British Museum")),
])
def test_anything_doubtful_is_left_out(why, record):
    assert archive_listing(record, YEAR) is None, why


def test_free_elsewhere_only_when_the_creator_died_long_enough_ago():
    recent = archive_listing(changed(creator="Late, Artist, 1880-1960"), YEAR)
    assert recent is not None and not recent.worldwide and "may still be protected" in recent.rights
    unknown = archive_listing(changed(creator=None), YEAR)
    assert unknown is not None and unknown.creator == "Unknown" and not unknown.worldwide


def test_the_cutoff_moves_every_new_year():
    assert public_domain_until(2026) == 1930
    record = changed(date="1931")
    assert archive_listing(record, 2026) is None and archive_listing(record, 2027) is not None


def test_names_and_titles_are_tidied():
    assert person("De Beck, Billy, 1890-1942, author, illustrator") == "Billy De Beck"
    assert person("Winsor McCay") == "Winsor McCay"
    listing = archive_listing(changed(title="Fipps, der Affe [microform]"), YEAR)
    assert listing.title == "Fipps, der Affe"


def test_the_query_only_asks_for_old_library_scans():
    query = archive_query('Punch  "cartoons" ) OR x:*', YEAR)
    assert query.startswith('((title:"punch" OR creator:"punch") AND (title:"cartoons" OR creator:"cartoons")')
    assert '(title:"or" OR creator:"or")) AND subject:(' in query  # quoted words; nothing can change the query
    assert "NOT title:(catalogue" in query
    assert "date:[1800-01-01 TO 1930-12-31]" in query and "scanningcenter:*" in query
    assert "comics_inbox" in query and "inlibrary" in query
    assert archive_query("  a ", YEAR) == "" and archive_query("", YEAR) == ""


class SearchInternet(FakeInternet):
    def __init__(self, docs, record=None):
        super().__init__()
        self.docs, self.record = docs, record

    def json(self, service, url, cancelled=None, headers=None):
        if "advancedsearch.php" in url:
            self.asked.append(url)
            return {"response": {"numFound": len(self.docs), "docs": self.docs}}
        if "/metadata/" in url and self.record is not None:
            self.asked.append(url)
            return {"metadata": self.record, "files": [
                {"name": "x_jp2.zip", "format": "Single Page Processed JP2 ZIP", "size": "900", "sha1": "a" * 40}]}
        return super().json(service, url, cancelled, headers)


def search_service(tmp_path, internet):
    clock = datetime.datetime(YEAR, 6, 1).timestamp()
    return DiscoverService(internet, tmp_path / "cache", tmp_path / "comics", clock=lambda: clock)


def test_search_keeps_only_results_that_pass(tmp_path):
    spawn = changed(identifier="fwbwcc_gmail_01_201708", collection=["comics_inbox"], scanningcenter=None)
    internet = SearchInternet([LIBRARY_SCAN, spawn, LIBRARY_SCAN, "junk", {"identifier": 3}])
    found = search_service(tmp_path, internet).search_archive("McCutcheon")
    assert [f.key for f in found] == ["ia-cartoonsbymccutc00mccu_0"]
    asked = parse_qs(urlsplit(internet.asked[0]).query)
    assert urlsplit(internet.asked[0]).netloc == "archive.org" and "scanningcenter" in asked["fl[]"]
    search_service(tmp_path, internet).search_archive("McCutcheon")
    assert len(internet.asked) == 1  # remembered for a day
    assert search_service(tmp_path, internet).search_archive("a") == []


def test_unreadable_search_results(tmp_path):
    internet = SearchInternet([])
    internet.json = lambda *a, **k: {"nothing": True}
    with pytest.raises(RiftPanelError):
        search_service(tmp_path, internet).search_archive("cartoons")


def test_a_search_result_downloads_after_its_record_is_checked_again(tmp_path):
    internet = SearchInternet([], record=LIBRARY_SCAN)
    discover = search_service(tmp_path, internet)
    listing = discover.listing("ia-cartoonsbymccutc00mccu_0")  # as after a restart
    assert listing.title.startswith("Cartoons by McCutcheon") and not any("episodes.json" in u for u in internet.asked)
    assert discover.details(listing)["size"] == 900
    path = discover.fetch(listing)
    assert path.name.endswith("(1903).cbz")
    with zipfile.ZipFile(path) as archive:
        assert "Getty Research Institute" in archive.read("ComicInfo.xml").decode()


def test_a_record_that_changed_is_refused(tmp_path):
    internet = SearchInternet([], record=changed(collection=["comics_inbox"]))
    discover = search_service(tmp_path, internet)
    with pytest.raises(RiftPanelError, match="copyright checks"):
        discover.listing("ia-cartoonsbymccutc00mccu_0")
    good = archive_listing(LIBRARY_SCAN, YEAR)
    with pytest.raises(RiftPanelError, match="copyright checks"):
        discover.details(good)
    assert picture()  # the shared helper still works
