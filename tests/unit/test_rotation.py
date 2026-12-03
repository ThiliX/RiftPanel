import io

import pytest
from PIL import Image

from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor


@pytest.mark.parametrize("rotation, corner", [(0, (0, 0)), (90, (1, 0)), (180, (1, 1)), (270, (0, 1))])
def test_rotation_is_clockwise(rotation, corner):
    image = Image.new("RGB", (40, 60), "white")
    image.paste("red", (0, 0, 10, 10))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    out = PillowImageProcessor().decode(buffer.getvalue(), rotation=rotation)
    assert (out.width, out.height) == ((60, 40) if rotation % 180 else (40, 60))
    pixels = Image.frombytes("RGBA", (out.width, out.height), out.rgba)
    at = (corner[0] * (out.width - 1), corner[1] * (out.height - 1))
    assert pixels.getpixel(at)[:3] == (255, 0, 0)
