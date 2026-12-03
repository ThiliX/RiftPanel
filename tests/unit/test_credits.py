from riftpanel.core.application.services.credits_service import find_credits
from riftpanel.core.domain.credits import combine, from_comic_info, from_text, read_lines, tidy_name, to_text
from riftpanel.core.infrastructure.cache.credits_store import CreditsStore
from riftpanel.core.infrastructure.sources.factory import open_source
from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor
from riftpanel.core.application.services.import_service import ImportService
from conftest import image_bytes

PAGE = ["Writer. JANE DOE Pencils: SAM O'NEIL", "Inks: ANA DeCASTRO Colors: JO MARCH and LI WEI",
        "Premium Variant Cover: SOME ONE", "Editor: KAY LEE Assoc. Editor: LIZ RAY"]


def test_reads_roles_and_names():
    page = read_lines(PAGE)
    assert page["Writer"] == ["Jane Doe"] and page["Pencils"] == ["Sam O'Neil"]
    assert page["Inks"] == ["Ana DeCastro"] and page["Colors"] == ["Jo March", "Li Wei"]
    assert page["Editor"] == ["Kay Lee"] and page["Associate editor"] == ["Liz Ray"]
    assert "Cover" not in page


def test_story_text_is_not_credits():
    assert read_lines(["THE WRITER: WHO KNOWS?", "Cover me!", "He was created by accident."]) == {}
    assert read_lines(["Art: an all-star lineup including", "Cover: JIM LEE"]) == {}


def test_misread_names_lose():
    good, bad = read_lines(PAGE), read_lines([line.replace("JANE DOE", "JANE DOF") for line in PAGE])
    assert dict(combine([good, good, bad]))["Writer"] == ("Jane Doe",)


def test_comic_info():
    xml = b"<ComicInfo><Writer>Jane Doe, Al Fox</Writer><CoverArtist>Bo Li</CoverArtist></ComicInfo>"
    assert from_comic_info(xml) == (("Writer", ("Jane Doe", "Al Fox")), ("Cover", ("Bo Li",)))
    assert from_comic_info(b'<!DOCTYPE x [<!ENTITY a "b">]><ComicInfo><Writer>&a;</Writer></ComicInfo>') == ()
    assert from_comic_info(b"not xml") == ()


def test_text_round_trip():
    text = chr(10).join(["Writer: Jane Doe, Al Fox", "By: Bo Li"])
    assert to_text(from_text(text)) == text
    assert tidy_name("McKAY") == "McKay"


def test_file_comes_before_pages(make_zip, tmp_path):
    path = make_zip([("c/1.png", image_bytes()), ("c/ComicInfo.xml", b"<ComicInfo><Writer>Jane Doe</Writer></ComicInfo>")])
    source = open_source(path)
    comic = ImportService(PillowImageProcessor()).scan(source).comic
    assert find_credits(comic, source, lambda *_: []) == (("Writer", ("Jane Doe",)),)
    source.close()
    plain = open_source(make_zip([("1.png", image_bytes())], "plain.cbz"))
    assert dict(find_credits(comic, plain, lambda s, pages: [PAGE]))["Writer"] == ("Jane Doe",)
    plain.close()
    store = CreditsStore(tmp_path / "credits.json")
    assert store.get(comic) is None
    store.put(comic, "Writer: Jane Doe")
    assert CreditsStore(tmp_path / "credits.json").get(comic) == "Writer: Jane Doe"
