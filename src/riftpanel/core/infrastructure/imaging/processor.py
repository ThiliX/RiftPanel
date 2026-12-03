"""Image validation and display-size decoding with Pillow."""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass

from PIL import Image, ImageOps

from ...domain.exceptions import InvalidImageError

_FORMATS = ("JPEG", "PNG", "WEBP")
_EXIF_ORIENTATION = 0x0112
_TURNS = {
    90: Image.Transpose.ROTATE_270,  # Pillow counts anticlockwise
    180: Image.Transpose.ROTATE_180,
    270: Image.Transpose.ROTATE_90,
}
_DECODE_ERRORS = (OSError, SyntaxError, ValueError, EOFError, Image.DecompressionBombError)


@dataclass(frozen=True, slots=True)
class DecodedImage:
    """Tightly packed 8-bit RGBA pixels."""

    width: int
    height: int
    rgba: bytes

    @property
    def cost(self) -> int:
        return len(self.rgba)


class PillowImageProcessor:
    def __init__(self, max_pixels: int = 120_000_000) -> None:
        self._max_pixels = max_pixels

    def _open(self, data: bytes) -> Image.Image:
        # Only comic formats are allowed, whatever the file is called.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data), formats=_FORMATS)
        if image.width * image.height > self._max_pixels:
            raise InvalidImageError("The image has too many pixels.")
        return image

    def inspect(self, data: bytes) -> tuple[int, int]:
        try:
            image = self._open(data)
            width, height = image.size
            rotated = image.getexif().get(_EXIF_ORIENTATION, 1) in (5, 6, 7, 8)
            # getexif() may move the file position, so verify a fresh handle.
            self._open(data).verify()
        except _DECODE_ERRORS as error:
            raise InvalidImageError("The file is not a valid JPG, PNG or WEBP image.") from error
        if not width or not height:
            raise InvalidImageError("The image is empty.")
        return (height, width) if rotated else (width, height)

    def decode(self, data: bytes, max_width: int = 0, max_height: int = 0, rotation: int = 0) -> DecodedImage:
        """Decode, shrinking to fit the box (0 = unlimited). Never enlarges.

        ``rotation`` is clockwise degrees in steps of 90; the box applies after it.
        """
        try:
            image = self._open(data)
            if max_width > 0 or max_height > 0:
                # Lets the JPEG decoder skip detail that would be thrown away.
                box = max(max_width, max_height)
                image.draft("RGB", (box, box))
            image = ImageOps.exif_transpose(image).convert("RGBA")
            if rotation % 360 in _TURNS:
                image = image.transpose(_TURNS[rotation % 360])
        except _DECODE_ERRORS as error:
            raise InvalidImageError("The image is damaged.") from error
        scale = min(
            1.0,
            max_width / image.width if max_width > 0 else 1.0,
            max_height / image.height if max_height > 0 else 1.0,
        )
        if scale < 1.0:
            size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
            image = image.resize(size, Image.Resampling.LANCZOS, reducing_gap=2.0)
        return DecodedImage(image.width, image.height, image.tobytes())
