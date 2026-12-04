"""Keeps the interface itself offline, so a picture address can never reach the internet.

Every address QML uses passes through here on the interface thread. Anything that is
not on this PC becomes an address that leads nowhere. Nothing runs on Qt's network
thread, so Python can't stall it.

A few QML types skip that check, so QML's own connections also lead to a dead end.
"""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkProxy
from PySide6.QtQml import QQmlAbstractUrlInterceptor, QQmlNetworkAccessManagerFactory

_LOCAL = ("file", "qrc", "image", "data", "")


class LocalOnly(QQmlAbstractUrlInterceptor):
    def intercept(self, url: QUrl, kind) -> QUrl:
        if url.scheme().lower() in _LOCAL and not (url.scheme() == "file" and url.host()):
            return url
        return QUrl()  # an empty address fails at once, offline


class DeadEnd(QQmlNetworkAccessManagerFactory):
    """QML's connections all go to a proxy that doesn't exist, so they fail at once."""

    def create(self, parent):
        manager = QNetworkAccessManager(parent)
        manager.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.HttpProxy, "127.0.0.1", 9))
        return manager
