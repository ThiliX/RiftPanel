"""Exposes comic pages to QML as image://riftpanel/<page|thumb>/<session>/<index>[/<rotation>]
and library covers as image://riftpanel/cover/<comic id>/<version>."""

from __future__ import annotations

import logging

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from ...core.domain.exceptions import RiftPanelError
from ...core.infrastructure.imaging.page_loader import PageLoader
from ...core.infrastructure.imaging.processor import DecodedImage

log = logging.getLogger(__name__)


def to_qimage(image: DecodedImage) -> QImage:
    # The graphics card takes this format as it is. Converting here, on the image
    # thread, keeps large pages from stalling the drawing thread. It also copies the
    # pixels out of Python-owned memory.
    return QImage(
        image.rgba, image.width, image.height, image.width * 4, QImage.Format.Format_RGBA8888
    ).convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)


class PageImageProvider(QQuickImageProvider):
    def __init__(self, loader: PageLoader, discover=None, servers=None) -> None:
        super().__init__(
            QQuickImageProvider.ImageType.Image,
            QQuickImageProvider.Flag.ForceAsynchronousImageLoading,
        )
        self._loader = loader
        self._discover = discover
        self._servers = servers

    def requestImage(self, image_id: str, size: QSize, requested: QSize) -> QImage:  # noqa: N802
        """Runs on Qt's image thread. An empty image makes QML show its error state."""
        try:
            if image_id.startswith("server/") and self._servers is not None:
                return to_qimage(self._servers.cover(image_id.split("/")[1]))
            if image_id.startswith("discover/") and self._discover is not None:
                return to_qimage(self._discover.cover(image_id.split("/")[1]))
            if image_id.startswith(("cover/", "back/", "wide/")):
                side, comic_id, *_ = image_id.split("/")
                return to_qimage(self._loader.cover(int(comic_id), back=side == "back", wide=side == "wide"))
            if image_id.startswith("strip/"):  # strip/session/page/part/width
                _, session, index, part, width = image_id.split("/")[:5]
                return to_qimage(self._loader.strip(int(session), int(index), int(width), int(part)))
            kind, session, index, *extra = image_id.split("/")
            rotation = int(extra[0]) if extra else None
            if kind == "thumb":
                image = self._loader.thumbnail(int(session), int(index), rotation)
            else:
                image = self._loader.page(
                    int(session),
                    int(index),
                    max(0, requested.width()),
                    max(0, requested.height()),
                    rotation,
                )
            return to_qimage(image)
        except RiftPanelError as error:
            log.info("Image %s unavailable: %s", image_id, error)
        except Exception:
            log.exception("Image %s failed", image_id)
        return QImage()
