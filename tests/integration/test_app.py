"""Drives the real QML interface in a hidden window, without a GPU."""

import pytest
from conftest import image_bytes
from PySide6.QtCore import Q_ARG, QEventLoop, QMetaObject, QObject, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from riftpanel.bootstrap import Application
from riftpanel.core.infrastructure.settings.json_settings import JsonSettings


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(check, timeout=5000):
    for _ in range(timeout // 20):
        if check():
            return
        wait(20)
    raise AssertionError("timed out")


@pytest.fixture(scope="session")
def qt():
    QQuickStyle.setStyle("Basic")
    return QGuiApplication.instance() or QGuiApplication([])


class Ui:
    def __init__(self, data):
        self.app = Application(data)
        self.warnings = []
        self.app.engine.warnings.connect(lambda ws: self.warnings.extend(w.toString() for w in ws))
        assert self.app.load()
        self.window = self.app.engine.rootObjects()[0]
        self.app.settings.set_value("animation_ms", 250)
        self.app.settings.set_value("sound_enabled", False)
        self.window.requestActivate()
        wait(100)

    screen = property(lambda self: self.window.property("currentScreen"))
    label = property(lambda self: self.app.reader.property("pageLabel"))
    book = property(lambda self: self.window.findChild(QObject, "bookView"))

    def read(self, path):
        self.app.importer.open_path(str(path))
        wait_until(lambda: self.app.importer.property("state") == "review")
        assert self.screen == "import"
        self.app.importer.startReading()
        wait(400)
        assert self.screen == "reader"

    def key(self, key):
        QTest.keyClick(self.window, key)
        wait(450)

    def turn(self, delta):
        QMetaObject.invokeMethod(self.book, "turn", Q_ARG("QVariant", delta))
        wait(450)


@pytest.fixture
def ui(qt, tmp_path):
    ui = Ui(tmp_path / "data")
    yield ui
    ui.window = None
    ui.app.shutdown()
    unexpected = [w for w in ui.warnings if "Failed to get image" not in w]
    assert not unexpected, unexpected


def test_starts_on_home_and_falls_back_without_gpu(ui):
    assert ui.screen == "home"
    assert ui.book.property("curling") is False


def test_read_folder_with_keyboard(ui, comic_folder):
    ui.read(comic_folder)
    assert ui.label == "1 / 5"
    ui.key(Qt.Key.Key_Right)
    assert ui.label == "2–3 / 5"
    ui.key(Qt.Key.Key_Left)
    ui.key(Qt.Key.Key_Left)
    assert ui.label == "1 / 5"
    for _ in range(9):
        QTest.keyClick(ui.window, Qt.Key.Key_Right)
        wait(20)
    wait(450)
    assert ui.label == "4–5 / 5"
    ui.key(Qt.Key.Key_F)
    assert ui.window.visibility() == QWindow.Visibility.FullScreen
    ui.key(Qt.Key.Key_Escape)
    assert ui.window.visibility() == QWindow.Visibility.Windowed and ui.screen == "reader"
    ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "home"


def test_mouse_click_and_drag(ui, make_zip):
    ui.read(make_zip([(f"{n}.png", image_bytes()) for n in range(1, 8)]))
    width, height = ui.window.width(), ui.window.height()
    click = lambda x: (QTest.mouseClick(ui.window, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier, QPoint(int(x), height // 2)), wait(450))
    click(width * 0.75)
    assert ui.label == "2–3 / 7"
    click(width * 0.25)
    assert ui.label == "1 / 7"
    ui.turn(1)

    def drag(x0, x1):
        y = int(height * 0.8)
        left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(ui.window, left, none, QPoint(int(x0), y))
        for i in range(1, 11):
            QTest.mouseMove(ui.window, QPoint(int(x0 + (x1 - x0) * i / 10), y - i * 4))
            wait(10)
        wait(120)
        QTest.mouseRelease(ui.window, left, none, QPoint(int(x1), y - 40))
        wait(450)

    drag(width * 0.8, width * 0.7)
    assert ui.label == "2–3 / 7"
    drag(width * 0.8, width * 0.2)
    assert ui.label == "4–5 / 7"


def test_direction_and_mode_keep_the_page(ui, comic_folder):
    ui.read(comic_folder)
    ui.turn(1)
    ui.app.settings.set_value("reading_direction", "rtl")
    assert ui.label == "2–3 / 5"
    ui.key(Qt.Key.Key_Left)
    assert ui.label == "4–5 / 5"
    ui.app.settings.set_value("page_mode", "single")
    assert ui.label == "4 / 5"
    ui.turn(-1)
    assert ui.label == "3 / 5"


def test_missing_page_does_not_crash(ui, comic_folder):
    ui.read(comic_folder)
    for name in ("page10.png", "page11.png"):
        (comic_folder / name).unlink()
    ui.turn(1)
    ui.turn(1)
    assert ui.label == "4–5 / 5"
    ui.window.resize(900, 600)
    wait(500)


def test_errors_and_cancel_return_home(ui, comic_folder, tmp_path):
    ui.app.importer.openUrl(QUrl.fromLocalFile(str(tmp_path / "gone.cbz")))
    wait_until(lambda: ui.app.importer.property("state") == "error")
    assert ui.screen == "home" and "gone.cbz" in ui.app.importer.property("error")
    ui.app.importer.openUrl(QUrl("https://example.com/a.cbz"))
    assert "this computer" in ui.app.importer.property("error")
    ui.app.importer.open_path(str(comic_folder))
    ui.app.importer.cancel()
    wait(300)
    assert ui.screen == "home" and ui.app.importer.property("state") == "idle"


def test_settings_survive_restart(qt, tmp_path):
    ui = Ui(tmp_path)
    ui.app.settings.set_value("reading_direction", "rtl")
    ui.window = None
    ui.app.shutdown()
    assert JsonSettings(tmp_path / "settings.json").get("reading_direction") == "rtl"
