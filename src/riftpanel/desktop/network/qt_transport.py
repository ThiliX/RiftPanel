"""Talks to the internet through Qt and Windows' own security (Schannel).

This is the only module that may open a connection. A test enforces it.

Qt's network objects are not safe to use from many threads at once, so all of them
live on one thread of their own. Other threads hand over a request and wait.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from urllib.parse import urljoin

import shiboken6
from PySide6.QtCore import QMetaObject, QObject, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkCookieJar,
    QNetworkProxyFactory,
    QNetworkReply,
    QNetworkRequest,
    QSsl,
    QSslConfiguration,
)

from ...core.application.ports.http_client import Answer, Progress
from ...core.domain.network import (
    RequestCancelledError,
    Service,
    ServiceUnavailableError,
    TooLargeError,
    UnsafeAddressError,
    check_address,
)

log = logging.getLogger(__name__)
_REDIRECTS = 5
_QUIET = 20_000  # ms without any data
_CHUNK = 256 * 1024


class _NoCookies(QNetworkCookieJar):
    def cookiesForUrl(self, url):  # noqa: N802
        return []

    def setCookiesFromUrl(self, cookies, url):  # noqa: N802
        return False


@dataclass(eq=False)
class _Job:
    service: Service
    url: str
    headers: Mapping[str, str]
    limit: int
    stopped: Callable[[], bool]
    write: Callable[[bytes], None] | None
    progress: Progress
    method: str = "GET"  # or POST and PATCH, with a small JSON body
    payload: bytes = b""
    redirects: int = 0
    done: threading.Event = field(default_factory=threading.Event)
    answer: Answer | None = None
    error: Exception | None = None
    # used on the network thread only
    reply: QNetworkReply | None = None
    body: bytearray = field(default_factory=bytearray)
    received: int = 0


class _Worker(QObject):
    """Lives on the network thread and runs every request there."""

    submit = Signal(object)

    def __init__(self, agent: bytes, check: Callable[[str, Service], str]) -> None:
        super().__init__()
        self._agent, self._check = agent, check
        self._manager: QNetworkAccessManager | None = None
        self._timer: QTimer | None = None
        self._jobs: set[_Job] = set()
        self.submit.connect(self._begin)

    @Slot()
    def setup(self) -> None:
        self._manager = QNetworkAccessManager(self)
        self._manager.setCookieJar(_NoCookies(self._manager))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(50)

    @Slot()
    def teardown(self) -> None:
        """Runs on the network thread: Qt's network objects must also end there."""
        for job in list(self._jobs):
            self._fail(job, RequestCancelledError("Cancelled."))
        for thing in (self._timer, self._manager):
            if thing is not None and shiboken6.isValid(thing):
                if isinstance(thing, QTimer):
                    thing.stop()
                shiboken6.delete(thing)
        self._timer = self._manager = None

    @Slot(object)
    def _begin(self, job: _Job) -> None:
        try:
            self._check(job.url, job.service)
            address = QUrl(job.url, QUrl.ParsingMode.StrictMode)
            if not address.isValid():
                raise UnsafeAddressError("This internet address is not valid.")
            if job.stopped():
                raise RequestCancelledError("Cancelled.")
        except Exception as error:
            self._finish(job, error=error)
            return
        request = QNetworkRequest(address)
        a = QNetworkRequest.Attribute
        request.setAttribute(a.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setAttribute(a.CacheLoadControlAttribute, QNetworkRequest.CacheLoadControl.AlwaysNetwork)
        request.setAttribute(a.CacheSaveControlAttribute, False)
        request.setAttribute(a.CookieLoadControlAttribute, QNetworkRequest.LoadControl.Manual)
        request.setAttribute(a.CookieSaveControlAttribute, QNetworkRequest.LoadControl.Manual)
        request.setAttribute(a.AuthenticationReuseAttribute, QNetworkRequest.LoadControl.Manual)
        # One connection per request is slower, but some servers drop requests that share one.
        request.setAttribute(a.Http2AllowedAttribute, False)
        request.setTransferTimeout(_QUIET)
        request.setRawHeader(b"User-Agent", self._agent)
        if job.write is not None:  # bytes must match the promised size
            request.setRawHeader(b"Accept-Encoding", b"identity")
        for name, value in job.headers.items():
            request.setRawHeader(name.encode("ascii"), value.encode("ascii"))
        tls = QSslConfiguration.defaultConfiguration()
        tls.setProtocol(QSsl.SslProtocol.TlsV1_2OrLater)
        request.setSslConfiguration(tls)
        job.body, job.received = bytearray(), 0
        assert self._manager is not None
        if job.method == "GET":
            reply = self._manager.get(request)
        else:
            request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
            reply = self._manager.sendCustomRequest(request, job.method.encode("ascii"), job.payload)
        reply.setReadBufferSize(4 * 1024 * 1024)
        job.reply = reply
        self._jobs.add(job)
        reply.readyRead.connect(lambda: self._read(job))
        reply.finished.connect(lambda: self._finished(job))

    @staticmethod
    def _status(reply: QNetworkReply) -> int:
        return int(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0)

    def _read(self, job: _Job) -> None:
        reply = job.reply
        if reply is None or job.done.is_set():
            return
        try:
            good = 200 <= self._status(reply) < 300
            total = int(reply.header(QNetworkRequest.KnownHeaders.ContentLengthHeader) or 0)
            if good and total > job.limit:
                raise TooLargeError(f"{job.service.name} sent more than expected.")
            while data := bytes(reply.read(_CHUNK).data()):
                job.received += len(data)
                if job.received > job.limit:
                    raise TooLargeError(f"{job.service.name} sent more than expected.")
                if not good:
                    continue  # an error page or a redirect: not wanted
                if job.write is None:
                    job.body.extend(data)
                else:
                    job.write(data)
                    job.progress(job.received, total)
        except Exception as error:  # too large, or a full disk
            self._fail(job, error)

    def _finished(self, job: _Job) -> None:
        reply = job.reply
        if reply is None or job.done.is_set():
            return
        self._read(job)
        if job.done.is_set():
            return
        code, error = self._status(reply), reply.error()
        found = {bytes(k.data()).decode("latin-1").lower(): bytes(v.data()).decode("latin-1")
                 for k, v in reply.rawHeaderPairs()}
        self._drop(job)
        e = QNetworkReply.NetworkError
        if error == e.SslHandshakeFailedError:
            self._finish(job, error=ServiceUnavailableError(
                f"The connection to {job.service.name} is not secure, so it was stopped.", 495))
            return
        # Qt reports HTTP errors too; those are told apart by their status.
        if code == 0 or (error != e.NoError and code < 400):
            log.info("%s: %s", job.service.key, error)
            self._finish(job, error=ServiceUnavailableError(
                f"{job.service.name} could not be reached. Check your internet connection."))
            return
        if code in (301, 302, 303, 307, 308):
            if job.method != "GET":  # never sent on somewhere else
                self._finish(job, error=ServiceUnavailableError(f"{job.service.name} moved this. Check the address.", 400))
                return
            if job.redirects >= _REDIRECTS:
                self._finish(job, error=ServiceUnavailableError(f"{job.service.name} sent RiftPanel in circles.", 500))
                return
            target = urljoin(job.url, found.get("location", ""))
            if QUrl(target).host() != QUrl(job.url).host():
                # A key must never travel to another host. Harmless details, like which
                # part of a file is wanted, go along.
                job.headers = {k: v for k, v in job.headers.items() if k.lower() not in ("authorization", "cookie", "x-api-key")}
            job.url, job.redirects = target, job.redirects + 1
            self._begin(job)
            return
        self._finish(job, answer=Answer(code, found, bytes(job.body)))

    def _poll(self) -> None:
        for job in list(self._jobs):
            try:
                stop = job.stopped()
            except Exception:
                stop = True
            if stop:
                self._fail(job, RequestCancelledError("Cancelled."))

    def _fail(self, job: _Job, error: Exception) -> None:
        reply = job.reply
        self._drop(job)
        if reply is not None:
            reply.abort()
        self._finish(job, error=error)

    def _drop(self, job: _Job) -> None:
        self._jobs.discard(job)
        reply, job.reply = job.reply, None
        if reply is not None:
            try:
                reply.readyRead.disconnect()
                reply.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            reply.deleteLater()

    @staticmethod
    def _finish(job: _Job, answer: Answer | None = None, error: Exception | None = None) -> None:
        if not job.done.is_set():
            job.answer, job.error = answer, error
            job.done.set()


class QtTransport:
    _proxies_set = False  # Windows' proxy settings are switched on once: doing it again swaps a shared object

    def __init__(self, version: str, check: Callable[[str, Service], str] = check_address) -> None:
        if not QtTransport._proxies_set:
            QNetworkProxyFactory.setUseSystemConfiguration(True)
            QtTransport._proxies_set = True
        self._thread = QThread()
        self._thread.setObjectName("network")
        self._worker = _Worker(f"RiftPanel/{version}".encode(), check)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.setup)
        self._thread.start()
        self._closed = False

    def get(
        self,
        service: Service,
        url: str,
        headers: Mapping[str, str],
        limit: int,
        stopped: Callable[[], bool],
        write: Callable[[bytes], None] | None = None,
        progress: Progress = lambda done, total: None,
    ) -> Answer:
        if self._closed:
            raise RequestCancelledError("Cancelled.")
        job = _Job(service, url, dict(headers), limit, stopped, write, progress)
        self._worker.submit.emit(job)
        while not job.done.wait(0.5):
            if self._closed or not self._thread.isRunning():
                raise RequestCancelledError("Cancelled.")
        if job.error is not None:
            raise job.error
        assert job.answer is not None
        return job.answer

    def send(
        self,
        service: Service,
        url: str,
        method: str,
        payload: bytes,
        headers: Mapping[str, str],
        limit: int,
        stopped: Callable[[], bool],
    ) -> Answer:
        """A POST or PATCH with a JSON body. Redirects are refused, so it is never sent anywhere else."""
        if method not in ("POST", "PATCH", "PUT"):
            raise ValueError(method)
        if self._closed:
            raise RequestCancelledError("Cancelled.")
        job = _Job(service, url, dict(headers), limit, stopped, None, lambda done, total: None, method, payload)
        self._worker.submit.emit(job)
        while not job.done.wait(0.5):
            if self._closed or not self._thread.isRunning():
                raise RequestCancelledError("Cancelled.")
        if job.error is not None:
            raise job.error
        assert job.answer is not None
        return job.answer

    def close(self) -> None:
        """Stop the network thread. Requests still waiting are cancelled."""
        if self._closed:
            return
        self._closed = True
        if self._thread.isRunning():
            QMetaObject.invokeMethod(self._worker, "teardown", Qt.ConnectionType.BlockingQueuedConnection)
            self._thread.quit()
            self._thread.wait(3000)
