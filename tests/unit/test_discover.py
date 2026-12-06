import io
import zipfile

import pytest
from PIL import Image

from riftpanel.core.application.services.discover_service import DiscoverService
from riftpanel.core.domain.discover import CLASSICS, PEPPER, classic_rights, episode_title, safe_file_name, search
from riftpanel.core.domain.exceptions import RiftPanelError
from riftpanel.core.domain.network import DamagedDownloadError, ServiceUnavailableError
from riftpanel.core.infrastructure.discover.packager import comic_info, pages_in_zip, write_cbz


def picture(fmt="JPEG", size=(40, 60)):
    out = io.BytesIO()
    Image.new("RGB", size, "navy").save(out, fmt)
    return out.getvalue()


EPISODES = [
    {"name": "ep01_Potion-of-Flight", "total_pages": 4, "translated_languages": ["fr", "en"]},
    {"name": "ep02_Rainbow-potions", "total_pages": 6, "translated_languages": ["de"]},
    {"name": "../evil", "total_pages": 4, "translated_languages": ["en"]},
    {"name": "ep03_X", "total_pages": 999, "translated_languages": ["en"]},
    {"name": "ep04_Y", "total_pages": 4, "translated_languages": []},
    {"nothing": True},
    "not a dict",
]


class FakeInternet:
    def __init__(self, episodes=EPISODES):
        self.episodes, self.asked, self.zip = episodes, [], b""

    def json(self, service, url, cancelled=None, headers=None):
        self.asked.append(url)
        if url.endswith("episodes.json"):
            return self.episodes
        if url.endswith("langs.json"):
            return {"fr": {"name": "French"}, "en": {"name": "English"}, "bad": 3}
        if "/metadata/" in url:
            return {"metadata": {"imagecount": "3"}, "files": [
                {"name": "x_jp2.zip", "format": "Single Page Processed JP2 ZIP", "size": "900", "sha1": "a" * 40},
                {"name": "big_jp2.zip", "format": "Single Page Processed JP2 ZIP", "size": "9000", "sha1": "b" * 40},
            ]}
        raise AssertionError(url)

    def picture(self, service, url, cancelled=None):
        self.asked.append(url)
        return picture()

    def download(self, service, url, target, size, sha1, cancelled, progress, resume=False):
        self.asked.append(url)
        assert (size, sha1) == (900, "a" * 40)
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, "w") as archive:
            for n in (2, 1, 3):
                archive.writestr(f"x_jp2/x_{n:04}.jp2", picture("JPEG2000"))
            archive.writestr("x_jp2/readme.txt", "not a page")
        return target


def service(tmp_path, internet=None):
    return DiscoverService(internet or FakeInternet(), tmp_path / "cache", tmp_path / "comics")


def test_titles_and_names():
    assert episode_title("ep01_Potion-of-Flight") == (1, "Potion of Flight")
    assert episode_title("../ep01") is None and episode_title("ep1_x") is None
    assert safe_file_name('a/b:c*?"<>| ') == "abc" and safe_file_name("...") == "Comic"


def test_rights():
    nemo = next(c for c in CLASSICS if "Rarebit" in c.title)
    text, worldwide = classic_rights(nemo, 2026)
    assert "1905" in text and "1934" in text and worldwide
    unknown = next(c for c in CLASSICS if not c.died)
    assert classic_rights(unknown, 2026)[1] is False
    assert all(c.year < 1931 for c in CLASSICS)


def test_listings_skip_anything_odd(tmp_path):
    found = service(tmp_path).listings()
    pepper = [f for f in found if f.source == PEPPER]
    assert [p.key for p in pepper] == ["pc-01", "pc-02"]
    assert pepper[0].cover_url.endswith("/ep01_Potion-of-Flight/low-res/en_Pepper-and-Carrot_by-David-Revoy_E01.jpg")
    assert pepper[1].cover_url.endswith("/de_Pepper-and-Carrot_by-David-Revoy_E02.jpg")
    assert len(found) == len(CLASSICS) + 2
    assert [f.key for f in search(found, "rarebit mccay")] == ["ia-DreamsOfTheRarebitFiend_201804"]
    assert len(search(found, "", PEPPER)) == 2


def test_answers_are_remembered(tmp_path):
    internet = FakeInternet()
    service(tmp_path, internet).listings()
    service(tmp_path, internet).listings()
    assert sum(u.endswith("episodes.json") for u in internet.asked) == 1
    with pytest.raises(ServiceUnavailableError):
        service(tmp_path / "other", FakeInternet(episodes={"not": "a list"})).listings()


def test_pepper_download(tmp_path):
    internet = FakeInternet()
    discover = service(tmp_path, internet)
    episode = next(f for f in discover.listings() if f.key == "pc-01")
    path = discover.fetch(episode, "fr")
    assert path.name == "Pepper&Carrot Episode 1 Potion of Flight (fr).cbz"
    pages = [u for u in internet.asked if "/hi-res/" in u]
    assert [u[-7:] for u in pages] == ["P01.jpg", "P02.jpg", "P03.jpg"] and all("/fr_" in u for u in pages)
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == ["ComicInfo.xml", "page0001.jpg", "page0002.jpg", "page0003.jpg"]
        info = archive.read("ComicInfo.xml").decode()
    assert "David Revoy" in info and "Creative Commons Attribution 4.0" in info
    asked = len(internet.asked)
    assert discover.fetch(episode, "fr") == path and len(internet.asked) == asked  # already here
    with pytest.raises(RiftPanelError):
        discover.fetch(episode, "xx")
    assert discover.language_names()["fr"] == "French"


def test_classic_download(tmp_path):
    discover = service(tmp_path)
    classic = next(f for f in discover.listings() if f.key == "ia-unl_gassygus")
    assert discover.details(classic) == {"pages": 3, "size": 900}
    path = discover.fetch(classic)
    assert path.name == "Gassy Gus Safety First (1925).cbz"
    with zipfile.ZipFile(path) as archive:
        assert len([n for n in archive.namelist() if n.endswith(".jpg")]) == 3
        info = archive.read("ComicInfo.xml").decode()
    assert "public domain" in info and "<Writer>" not in info  # the artist is unknown
    assert not list((tmp_path / "cache").glob("*.zip"))  # the scan zip is removed


def test_unsafe_scan_zips_are_refused(tmp_path):
    path = tmp_path / "bad.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("../escape.jp2", b"x")
    with pytest.raises(DamagedDownloadError):
        pages_in_zip(path)
    path.write_bytes(b"not a zip")
    with pytest.raises(DamagedDownloadError):
        pages_in_zip(path)


def test_cbz_needs_real_pages(tmp_path):
    target = tmp_path / "a.cbz"
    with pytest.raises(DamagedDownloadError):
        write_cbz(target, [b"not a picture"], comic_info("A", "B", 1900, "", ""))
    with pytest.raises(DamagedDownloadError):
        write_cbz(target, [], comic_info("A", "B", 1900, "", ""))
    assert list(tmp_path.iterdir()) == []
    write_cbz(target, [picture("PNG")], comic_info("A <b>", "B", 1900, "n", "https://x"))
    with zipfile.ZipFile(target) as archive:
        assert "A &lt;b&gt;" in archive.read("ComicInfo.xml").decode()


def test_file_names_never_name_a_windows_device():
    for title in ("CON", "nul", "Aux", "COM1", "lpt9", "  prn  "):
        name = safe_file_name(title)
        assert name.endswith("_") and name.rstrip("_").strip().upper() == title.strip().upper()
    assert safe_file_name("Con.cbz") == "Con.cbz_"
    assert safe_file_name("Console Wars") == "Console Wars"  # only the exact names
    assert safe_file_name("a" * 119 + ". b") == "a" * 119  # never ends in a dot or space after shortening


def test_the_packager_only_decodes_scan_formats():
    from riftpanel.core.infrastructure.discover.packager import _jpeg

    gif = io.BytesIO()
    Image.new("RGB", (40, 60), "navy").save(gif, "GIF")
    with pytest.raises(DamagedDownloadError):
        _jpeg(gif.getvalue())
    assert _jpeg(picture("PNG"))[:3] == b"\xff\xd8\xff"  # still converts what scans use
