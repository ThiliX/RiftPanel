import io
import json

import pytest
from conftest import image_bytes
from PIL import Image

from riftpanel.core.domain.exceptions import InvalidImageError
from riftpanel.core.infrastructure.cache.lru_cache import LruCache
from riftpanel.core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from riftpanel.core.infrastructure.imaging.processor import DecodedImage, PillowImageProcessor
from riftpanel.core.infrastructure.settings.json_settings import DEFAULTS, JsonSettings


def pixels(cost):
    return DecodedImage(1, 1, b"x" * cost)


def test_lru_evicts_oldest_and_stays_bounded():
    cache = LruCache(100)
    cache.put("a", pixels(40))
    cache.put("b", pixels(40))
    cache.get("a")
    cache.put("c", pixels(40))
    assert cache.get("b") is None and cache.get("a") and cache.get("c")
    cache.put("a", pixels(10))
    assert cache.total_cost == 50
    cache.put("huge", pixels(101))
    assert cache.get("huge") is None and len(cache) == 2


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_decode_keeps_aspect_and_never_enlarges(fmt):
    processor = PillowImageProcessor()
    data = image_bytes(fmt, (600, 900))
    assert processor.inspect(data) == (600, 900)
    small = processor.decode(data, 0, 300)
    assert (small.width, small.height) == (200, 300)
    assert len(small.rgba) == 200 * 300 * 4
    assert processor.decode(data, 5000, 5000).width == 600


def test_exif_rotation_is_applied():
    exif = Image.Exif()
    exif[0x0112] = 6
    data = image_bytes("JPEG", (100, 50), exif=exif)
    processor = PillowImageProcessor()
    assert processor.inspect(data) == (50, 100)
    assert processor.decode(data).width == 50


def test_bad_images_are_rejected():
    processor = PillowImageProcessor()
    gif = io.BytesIO()
    Image.new("P", (5, 5)).save(gif, "GIF")
    for data in (b"", b"nope", gif.getvalue()):
        with pytest.raises(InvalidImageError):
            processor.inspect(data)
        with pytest.raises(InvalidImageError):
            processor.decode(data)
    with pytest.raises(InvalidImageError):
        processor.decode(image_bytes("JPEG", (400, 400))[:300])
    with pytest.raises(InvalidImageError):
        PillowImageProcessor(max_pixels=10).inspect(image_bytes())


def test_thumbnail_cache_round_trip_and_cleanup(tmp_path):
    cache = ThumbnailDiskCache(tmp_path, max_bytes=1)
    assert cache.get("k") is None
    cache.put("k", DecodedImage(4, 4, b"\xff" * 64))
    assert cache.get("k").width == 4
    cache.cleanup()
    assert cache.get("k") is None


def test_settings_round_trip_and_bad_values(tmp_path):
    path = tmp_path / "settings.json"
    settings = JsonSettings(path)
    assert settings.set("reading_direction", "rtl") and not settings.set("reading_direction", "rtl")
    settings.set("sound_volume", 9)
    settings.save()
    again = JsonSettings(path)
    assert again.get("reading_direction") == "rtl" and again.get("sound_volume") == 1.0
    path.write_text(json.dumps({"page_mode": "sideways", "animation_ms": "x", "other": 1}))
    assert JsonSettings(path).get("page_mode") == DEFAULTS["page_mode"]
    path.write_text("{broken")
    assert JsonSettings(path).get("animation_ms") == DEFAULTS["animation_ms"]
