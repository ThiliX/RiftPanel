"""Which places on the internet RiftPanel may talk to, and how much it accepts."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

from .exceptions import RiftPanelError

MEGABYTE = 1024 * 1024


class NetworkError(RiftPanelError):
    """Something went wrong while using the internet."""


class InternetOffError(NetworkError):
    """The user has switched internet use off."""


class UnsafeAddressError(NetworkError):
    """The address is not one RiftPanel may use."""


class ServiceUnavailableError(NetworkError):
    """The service could not be reached, or answered with an error."""

    def __init__(self, message: str, status: int = 0, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.status, self.retry_after = status, retry_after

    @property
    def temporary(self) -> bool:
        return self.status in (0, 429) or self.status >= 500


class TooLargeError(NetworkError):
    """The answer is bigger than it may be."""


class DamagedDownloadError(NetworkError):
    """A downloaded file is not what the service promised."""


class RequestCancelledError(NetworkError):
    """The user cancelled, or the app is closing."""


@dataclass(frozen=True, slots=True)
class Service:
    """An approved service. Only its own hosts can be reached, also after a redirect."""

    key: str
    name: str
    hosts: tuple[str, ...]  # each also covers its subdomains
    check_url: str
    purpose: str
    requests_per_minute: int = 30
    max_answer: int = 8 * MEGABYTE
    max_download: int = 2048 * MEGABYTE
    needs_key: bool = False  # used only with the user's own key
    own: tuple[str, int] | None = None  # the user's own server: its scheme and port, and nothing else


def is_home_network(host: str) -> bool:
    """A place on the user's own network, where an unsecured connection is acceptable."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." not in host or host.endswith((".local", ".lan", ".home.arpa", ".internal"))
    return address.is_private or address.is_loopback or address.is_link_local


def own_server(key: str, name: str, url: str) -> Service:
    """A service for one comic server the user added. Raise if the address can't be used."""
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as error:
        raise UnsafeAddressError("This address is not valid.") from error
    host = (parts.hostname or "").rstrip(".").lower()
    if parts.scheme not in ("http", "https") or not host or any(c.isspace() for c in url.strip()):
        raise UnsafeAddressError("Type the server's full address, starting with http:// or https://.")
    if parts.username is not None or parts.password is not None:
        raise UnsafeAddressError("Put the user name and password in their own boxes, not in the address.")
    if parts.scheme == "http" and not is_home_network(host):
        raise UnsafeAddressError("Servers outside your home network need a secure address (https://).")
    port = port or (443 if parts.scheme == "https" else 80)
    return Service(key, name or host, (host,), url.strip(), "Your own comic server", requests_per_minute=240,
                   max_answer=16 * MEGABYTE, max_download=8192 * MEGABYTE, needs_key=True, own=(parts.scheme, port))


SERVICES: tuple[Service, ...] = (
    Service(
        "archive", "Internet Archive", ("archive.org",), "https://archive.org/robots.txt",
        "Old comics that are free to share", requests_per_minute=60,
    ),
    Service(
        "peppercarrot", "Pepper&Carrot", ("peppercarrot.com",), "https://www.peppercarrot.com/robots.txt",
        "A free comic by David Revoy", requests_per_minute=90,
    ),
    Service(
        "metron", "Metron", ("metron.cloud",), "https://metron.cloud/api/",
        "Comic details, with your own token", requests_per_minute=18, max_answer=4 * MEGABYTE, needs_key=True,
    ),
    Service(
        "metron-covers", "Metron covers", ("static.metron.cloud",), "https://static.metron.cloud/",
        "Cover pictures for comics found on Metron", requests_per_minute=90, max_answer=4 * MEGABYTE, needs_key=True,
    ),
)


def check_address(url: str, service: Service) -> str:
    """Return ``url`` if it belongs to ``service``, or raise."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise UnsafeAddressError("This internet address is not valid.") from error
    host = (parts.hostname or "").rstrip(".").lower()
    if any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        raise UnsafeAddressError("This internet address is not valid.")
    if service.own is not None:  # the user's server: exactly its own address, and nothing else
        scheme, own_port = service.own
        port = port or (443 if parts.scheme == "https" else 80)
        if (parts.scheme, host, port) != (scheme, service.hosts[0], own_port) or parts.username or parts.password:
            raise UnsafeAddressError(f"{service.name} pointed somewhere else, so RiftPanel stopped.")
        return url
    if parts.scheme != "https":
        raise UnsafeAddressError("RiftPanel only uses secure (https) addresses.")
    if parts.username is not None or parts.password is not None or port not in (None, 443):
        raise UnsafeAddressError("This internet address is not allowed.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise UnsafeAddressError("This internet address is not allowed.")
    if not any(host == h or host.endswith("." + h) for h in service.hosts):
        raise UnsafeAddressError(f"{service.name} pointed to a place RiftPanel does not trust.")
    return url
