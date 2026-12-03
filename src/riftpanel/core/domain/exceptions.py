"""Errors the UI may show to a reader. Messages are written for humans."""


class RiftPanelError(Exception):
    """Base class for expected, recoverable errors."""


class SourceUnavailableError(RiftPanelError):
    """The folder or archive is missing or cannot be read."""


class UnsupportedSourceError(RiftPanelError):
    """The path is not a kind of comic RiftPanel understands."""


class CorruptArchiveError(RiftPanelError):
    """The archive is damaged or encrypted."""


class UnsafeArchiveError(RiftPanelError):
    """The archive exceeds a safety limit."""


class InvalidImageError(RiftPanelError):
    """A page file is not a usable image."""


class EmptyComicError(RiftPanelError):
    """No usable pages were found."""


class LibraryError(RiftPanelError):
    """The library could not be read or changed."""


class DuplicateComicError(LibraryError):
    """The same source is already in the library."""


class ImportCancelledError(RiftPanelError):
    """The user cancelled a scan."""
