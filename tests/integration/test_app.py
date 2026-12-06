"""Drives the real QML interface in a hidden window, without a GPU."""

import pytest
from conftest import image_bytes
from PySide6.QtCore import Q_ARG, QEvent, QEventLoop, QMetaObject, QObject, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from riftpanel.bootstrap import Application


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
        self.window.setProperty("atHome", False)  # most tests start from the shelf
        self.app.settings.set_value("animation_ms", 250)
        self.app.settings.set_value("sound_enabled", False)
        self.window.resize(1280, 800)  # the test screen is smaller
        self.window.requestActivate()
        wait(100)

    screen = property(lambda self: self.window.property("currentScreen"))
    label = property(lambda self: self.app.reader.property("pageLabel"))
    book = property(lambda self: self.window.findChild(QObject, "bookView"))

    def read(self, path):
        self.app.importer.open_path(str(path))
        wait_until(lambda: self.app.importer.property("state") == "review")
        assert self.screen == "import"
        self.app.importer.save(True)
        wait_until(lambda: self.screen == "reader")
        wait(300)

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
    assert ui.screen == "details"
    ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "library"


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


def _delete(path):
    try:
        path.unlink()
        return True
    except PermissionError:
        return False


def test_missing_page_does_not_crash(ui, comic_folder):
    ui.read(comic_folder)
    for name in ("page10.png", "page11.png"):
        wait_until(lambda: _delete(comic_folder / name))  # the reader may still be preloading it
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
    again = Ui(tmp_path)
    assert again.app.settings.value("reading_direction") == "rtl"
    again.window = None
    again.app.shutdown()


def open_organizer(ui, path):
    ui.app.importer.open_path(str(path))
    wait_until(lambda: ui.app.importer.property("state") == "review")
    wait(300)
    return ui.app.importer.property("organizer")


def sources(organizer):
    return [item.source for item in organizer.arrangement.items]


def test_drag_a_page_to_a_new_place(ui, comic_folder):
    organizer = open_organizer(ui, comic_folder)
    grid = ui.window.findChild(QObject, "pageGrid")
    cell = grid.property("cellWidth")
    at = grid.mapToScene(QPoint(0, 0))
    point = lambda column: QPoint(int(at.x() + cell * column), int(at.y() + 100))
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ui.window, left, none, point(0.5))
    for step in range(1, 11):
        QTest.mouseMove(ui.window, point(0.5 + 2.2 * step / 10))
        wait(10)
    QTest.mouseRelease(ui.window, left, none, point(2.7))
    wait(300)
    assert sources(organizer) == [1, 2, 0, 3, 4]
    assert organizer.property("selected") == 2


def test_organizer_keyboard_and_reading_the_result(ui, comic_folder):
    organizer = open_organizer(ui, comic_folder)
    QTest.keyClick(ui.window, Qt.Key.Key_Right)
    assert organizer.property("selected") == 1
    QTest.keyClick(ui.window, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
    assert sources(organizer) == [1, 0, 2, 3, 4]
    QTest.keyClick(ui.window, Qt.Key.Key_R)
    QTest.keyClick(ui.window, Qt.Key.Key_C)
    QTest.keyClick(ui.window, Qt.Key.Key_Down)
    organizer.setProperty("selected", 4)
    QTest.keyClick(ui.window, Qt.Key.Key_Delete)
    assert sources(organizer) == [1, 0, 2, 3]
    QTest.keyClick(ui.window, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert len(sources(organizer)) == 5
    organizer.setProperty("title", "Renamed")
    before = {p: p.read_bytes() for p in comic_folder.iterdir()}
    ui.app.importer.save(True)
    wait_until(lambda: ui.screen == "reader")
    reader = ui.app.reader
    assert reader.property("title") == "Renamed" and ui.label == "1 / 5"
    comic = reader._comic
    assert [p.filename for p in comic.pages][:2] == ["page2.png", "page1.png"]
    assert comic.pages[0].rotation == 90 and comic.cover_index == 0 and comic.order_confirmed
    # The reader gets the rearranged, rotated page.
    image = ui.app.loader.page(reader.property("session"), 0)
    assert (image.width, image.height) == (90, 60)
    assert {p: p.read_bytes() for p in comic_folder.iterdir()} == before


def test_typing_in_details_does_not_trigger_page_shortcuts(ui, comic_folder):
    organizer = open_organizer(ui, comic_folder)
    screen = ui.window.findChild(QObject, "organizerScreen")
    screen.setProperty("tab", "details")
    wait(100)
    for _ in range(40):
        QTest.keyClick(ui.window, Qt.Key.Key_Tab)
        item = ui.window.activeFocusItem()
        if item is not None and item.property("maximumLength") == 200:
            break
    item.setProperty("cursorPosition", len(item.property("text")))
    for key in "rcX":
        QTest.keyClick(ui.window, key)
    assert organizer.property("title") == "My ComicrcX"
    assert not organizer.arrangement.is_changed


def test_position_box_reset_and_discard_prompt(ui, comic_folder):
    organizer = open_organizer(ui, comic_folder)
    box = ui.window.findChild(QObject, "positionInput")
    box.forceActiveFocus()
    wait(50)
    for key in (Qt.Key.Key_4, Qt.Key.Key_Return):
        QTest.keyClick(ui.window, key)
    assert sources(organizer) == [1, 2, 3, 0, 4]
    screen = ui.window.findChild(QObject, "organizerScreen")
    QMetaObject.invokeMethod(screen, "cancel")
    wait(300)
    dialog = ui.window.findChild(QObject, "discardDialog")
    assert dialog.property("visible") and ui.screen == "import"
    QMetaObject.invokeMethod(dialog, "close")
    wait(300)
    organizer.resetOrder()
    assert sources(organizer) == [0, 1, 2, 3, 4]
    QMetaObject.invokeMethod(screen, "cancel")
    wait(100)
    assert ui.screen == "home"


# -- library ---------------------------------------------------------------------
def add(ui, path):
    open_organizer(ui, path)
    ui.app.importer.save(False)
    wait(150)


def test_library_and_progress_survive_restart(qt, tmp_path, comic_folder):
    ui = Ui(tmp_path / "data")
    ui.read(comic_folder)
    ui.turn(1)
    ui.window = None
    ui.app.shutdown()  # closed while reading

    again = Ui(tmp_path / "data")
    assert again.screen == "library" and again.app.library.property("count") == 1
    again.app.library.read(1)
    wait_until(lambda: again.screen == "reader")
    assert again.label == "2–3 / 5"
    again.window = None
    again.app.shutdown()


def test_progress_is_saved_while_reading(ui, comic_folder):
    ui.read(comic_folder)
    ui.turn(1)
    wait(600)
    row = ui.app.database.query("SELECT * FROM reading_progress")[0]
    assert row["current_page_index"] == 1 and not row["completed"]
    ui.turn(1)
    wait(600)
    assert ui.app.database.query("SELECT completed FROM reading_progress")[0]["completed"]


def test_importing_twice_shows_the_saved_comic(ui, comic_folder):
    add(ui, comic_folder)
    ui.app.library.select(0)
    ui.app.importer.open_path(str(comic_folder))
    wait(100)
    assert ui.screen == "details" and "already" in ui.app.library.property("notice")


def test_edit_saved_comic_keeps_manual_order(ui, comic_folder):
    organizer = open_organizer(ui, comic_folder)
    organizer.move(0, 2)
    organizer.remove(4)
    ui.app.importer.save(False)
    wait(150)
    ui.app.importer.edit(1)
    wait_until(lambda: ui.app.importer.property("state") == "review")
    assert sources(organizer) == [1, 2, 0, 3] and not organizer.hasEdits()
    organizer.setProperty("title", "Edited")
    organizer.resetOrder()
    ui.app.importer.save(False)
    wait(150)
    assert ui.screen == "details" and ui.app.library.property("detail")["title"] == "Edited"
    assert ui.app.library.property("detail")["pages"] == 5


def test_search_filter_click_and_favorites(ui, comic_folder, make_zip):
    add(ui, comic_folder)
    add(ui, make_zip([("1.png", image_bytes())], "Zebra.cbz"))
    library = ui.app.library
    library.select(0)
    wait(200)
    assert library.property("count") == 2
    ui.window.findChild(QObject, "searchField").forceActiveFocus()
    for key in "zeb":
        QTest.keyClick(ui.window, key)
    assert library.property("count") == 1
    grid = ui.window.findChild(QObject, "comicGrid")
    at = grid.mapToScene(QPoint(60, 100)).toPoint()
    wait(200)
    QTest.mouseClick(ui.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
    wait(200)
    assert ui.screen == "details" and library.property("detail")["title"] == "Zebra"
    library.setFavorite(library.property("selectedId"), True)
    library.setProperty("search", "")
    library.setProperty("category", "favorites")
    assert library.property("count") == 1
    library.setProperty("category", "all")
    library.setProperty("status", "completed")
    assert library.property("count") == 0


def test_collections(ui, comic_folder):
    add(ui, comic_folder)
    library = ui.app.library
    assert library.addCollection("Mine") and not library.addCollection("mine")
    assert "already" in library.property("notice")
    library.setMember(1, True)
    library.showCollection(1)
    assert library.property("count") == 1 and library.property("heading") == "Mine"
    assert library.renameCollection(1, "Ours") and library.property("heading") == "Ours"
    library.removeCollection(1)
    assert library.property("category") == "all" and library.property("count") == 1


def test_remove_keeps_files(ui, comic_folder):
    add(ui, comic_folder)
    ui.app.library.removeSelected()
    wait(100)
    assert ui.screen == "home" and len(list(comic_folder.glob("*.png"))) == 5


def test_moved_files_can_be_found_again(ui, comic_folder, tmp_path):
    add(ui, comic_folder)
    wait(300)
    moved = comic_folder.rename(tmp_path / "moved")
    library = ui.app.library
    library.read(1)
    wait_until(lambda: not library.property("busy"))
    assert ui.screen == "details" and library.property("notice")
    ui.app.importer.edit(1)
    wait_until(lambda: ui.app.importer.property("state") == "error")
    ui.app.importer.cancel()
    library.relink(QUrl.fromLocalFile(str(tmp_path / "data")))
    wait_until(lambda: not library.property("busy"))
    assert "same comic" in library.property("notice")
    library.relink(QUrl.fromLocalFile(str(moved)))
    wait_until(lambda: not library.property("busy"))
    library.read(1)
    wait_until(lambda: ui.screen == "reader")


def test_damaged_library_still_starts(qt, tmp_path):
    (tmp_path / "library.db").write_bytes(b"broken" * 500)
    ui = Ui(tmp_path)
    assert "not be saved" in ui.window.findChild(QObject, "noticeText").property("text")
    ui.window = None
    ui.app.shutdown()
    assert (tmp_path / "library.db").read_bytes() == b"broken" * 500


# -- zoom, bookmarks, direction ------------------------------------------------------
def test_zoom_and_pan(ui, comic_folder):
    ui.read(comic_folder)
    ui.turn(1)
    width, height = ui.window.width(), ui.window.height()
    for _ in range(4):
        ui.key(Qt.Key.Key_Plus)
    assert ui.book.property("zoom") == pytest.approx(1.25**4)
    assert ui.book.property("panY") == 0  # keys zoom around the middle
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(ui.window, left, none, QPoint(width // 2, height // 2))
    QTest.mouseMove(ui.window, QPoint(width // 2 + 10, height // 2 + 60))
    QTest.mouseRelease(ui.window, left, none, QPoint(width // 2 + 10, height // 2 + 60))
    wait(200)
    assert ui.book.property("panY") == 60 and ui.label == "2–3 / 5"  # panned, not turned
    for _ in range(30):
        ui.window.findChild(QObject, "bookView").metaObject().invokeMethod(
            ui.book, "panTo", Q_ARG("QVariant", 99999), Q_ARG("QVariant", 99999))
    assert ui.book.property("panY") == ui.book.property("spareY")  # cannot leave the window
    ui.key(Qt.Key.Key_Right)
    assert ui.label == "4–5 / 5" and ui.book.property("zoomed")
    assert ui.book.property("panY") == ui.book.property("spareY")  # starts at the top
    ui.key(Qt.Key.Key_0)
    assert ui.book.property("zoom") == 1 and ui.book.property("panY") == 0


def test_wheel_zoom_keeps_the_point_under_the_mouse(ui, comic_folder):
    ui.read(comic_folder)
    ui.turn(1)
    call = lambda z, x, y: QMetaObject.invokeMethod(
        ui.book, "zoomTo", Q_ARG("QVariant", z), Q_ARG("QVariant", x), Q_ARG("QVariant", y))
    call(3, 640, 400)
    call(4, 700, 300)
    middle = ui.book.property("width") / 2
    assert (700 - middle) - (700 - middle) * 4 / 3 == pytest.approx(ui.book.property("panX"))
    call(99, 0, 0)
    assert ui.book.property("zoom") == 5
    call(0.1, 0, 0)
    assert ui.book.property("zoom") == 1 and ui.book.property("panX") == 0


def test_the_mouse_wheel_zooms_and_shift_moves_around(ui, comic_folder):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QGuiApplication, QWheelEvent

    ui.read(comic_folder)
    ui.turn(1)

    def roll(steps, modifiers=Qt.KeyboardModifier.NoModifier):
        at = QPointF(640, 400)
        event = QWheelEvent(at, ui.window.mapToGlobal(at), QPoint(), QPoint(0, 120 * steps),
                            Qt.MouseButton.NoButton, modifiers, Qt.ScrollPhase.NoScrollPhase, False)
        QGuiApplication.sendEvent(ui.window, event)
        wait(50)

    roll(2)
    zoom = ui.book.property("zoom")
    assert zoom > 1.3
    before = ui.book.property("panY")
    roll(-1, Qt.KeyboardModifier.ShiftModifier)
    assert ui.book.property("zoom") == zoom and ui.book.property("panY") != before  # moved, not zoomed
    roll(-10)
    assert ui.book.property("zoom") == 1


def test_the_mouse_back_button_goes_back(ui, comic_folder):
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QGuiApplication, QMouseEvent

    def back():
        at = QPointF(600, 400)
        for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            QGuiApplication.sendEvent(ui.window, QMouseEvent(kind, at, ui.window.mapToGlobal(at), Qt.MouseButton.BackButton,
                                                             Qt.MouseButton.BackButton, Qt.KeyboardModifier.NoModifier))
        wait(300)

    add(ui, comic_folder)
    ui.app.library.select(0)
    wait(200)
    ui.app.library.select(ui.app.library.property("home")[0]["id"])
    wait(300)
    assert ui.screen == "details"
    back()
    assert ui.screen != "details"
    ui.app.library.read(ui.app.library.property("home")[0]["id"])
    wait_until(lambda: ui.screen == "reader")
    wait(300)
    back()
    wait_until(lambda: ui.screen != "reader")


def test_bookmarks(qt, tmp_path, comic_folder):
    ui = Ui(tmp_path / "data")
    ui.read(comic_folder)
    ui.turn(1)
    ui.key(Qt.Key.Key_B)
    marks = ui.app.bookmarks
    assert marks.property("here") and marks.isMarked(1)
    mark = marks.property("items")[0]["id"]
    assert marks.setLabel(mark, "  The  fight ")
    ui.key(Qt.Key.Key_Home)
    assert ui.label == "1 / 5" and not marks.property("here")
    ui.window = None
    ui.app.shutdown()

    again = Ui(tmp_path / "data")
    again.app.library.read(1)
    wait_until(lambda: again.screen == "reader")
    wait(300)
    panel = again.window.findChild(QObject, "bookmarksPanel")
    QMetaObject.invokeMethod(panel, "open")
    wait(600)
    assert again.app.bookmarks.property("items")[0]["label"] == "The fight"
    # Clicking the bookmark jumps to its page.
    right = again.window.width()
    QTest.mouseClick(again.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(right - 240, 24 + 56 + 44))
    wait(600)
    assert again.label == "2–3 / 5" and not panel.property("opened")
    again.key(Qt.Key.Key_Home)
    # Its remove button only removes it.
    QMetaObject.invokeMethod(panel, "open")
    wait(600)
    QTest.mouseClick(again.window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(right - 24 - 4 - 20, 24 + 56 + 44))
    wait(400)
    assert again.app.bookmarks.property("items") == []
    assert again.label == "1 / 5" and panel.property("opened")
    again.window = None
    again.app.shutdown()
    assert not [w for w in again.warnings if "Failed to get image" not in w]


def test_each_comic_has_its_own_direction(ui, comic_folder, make_zip):
    ui.read(comic_folder)
    ui.turn(1)
    ui.app.library.setDirection(1, "rtl")
    assert ui.app.reader.property("rightToLeft") and ui.label == "2–3 / 5"
    ui.app.reader.close()
    ui.app.library.select(0)
    ui.read(make_zip([(f"{n}.png", image_bytes()) for n in range(5)]))
    assert not ui.app.reader.property("rightToLeft")
    ui.app.reader.close()
    ui.app.library.read(1)
    wait_until(lambda: ui.screen == "reader")
    assert ui.app.reader.property("rightToLeft")
    ui.app.library.setDirection(1, "")
    assert not ui.app.reader.property("rightToLeft")


def test_turning_without_animation(ui, comic_folder):
    ui.read(comic_folder)
    ui.app.settings.set_value("page_effect", "none")
    QMetaObject.invokeMethod(ui.book, "turn", Q_ARG("QVariant", 1))
    assert ui.label == "2–3 / 5"
    QMetaObject.invokeMethod(ui.book, "turn", Q_ARG("QVariant", -1))
    QMetaObject.invokeMethod(ui.book, "turn", Q_ARG("QVariant", -1))
    assert ui.label == "1 / 5"


# -- settings added for 1.0 ------------------------------------------------------------
def test_missing_files_are_listed(ui, comic_folder, tmp_path):
    add(ui, comic_folder)
    job = ui.app.maintenance
    job.checkFiles()
    wait_until(lambda: not job.property("busy"))
    assert "in place" in job.property("result")
    wait_until(lambda: not ui.app.check._busy)  # it reads the pages in the background
    wait(300)
    comic_folder.rename(tmp_path / "elsewhere")
    job.checkFiles()
    wait_until(lambda: not job.property("busy"))
    assert [m["id"] for m in job.property("missing")] == [1]


def test_previews_can_be_cleared(ui, comic_folder, tmp_path):
    open_organizer(ui, comic_folder)
    wait(500)
    job = ui.app.maintenance
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "settingsScreen"), "open")
    wait_until(lambda: not job.property("busy"))
    assert list((tmp_path / "data/thumbnails").glob("*.jpg"))
    job.clearPreviews()
    wait_until(lambda: not job.property("busy"))
    assert not list((tmp_path / "data/thumbnails").glob("*.jpg"))
    assert len(list(comic_folder.glob("*.png"))) == 5
    wait(300)


def test_reduced_motion_turns_at_once(ui, comic_folder):
    ui.read(comic_folder)
    ui.app.settings.set_value("reduce_motion", True)
    QMetaObject.invokeMethod(ui.book, "turn", Q_ARG("QVariant", 1))
    assert ui.label == "2–3 / 5"


def test_page_turn_sounds_vary(ui):
    if not ui.app.sounds._effects:
        pytest.skip("no audio support")
    sounds = ui.app.sounds._effects["page_turn"]
    assert len(sounds) == 5
    ui.app.settings.set_value("sound_enabled", True)
    ui.app.settings.set_value("sound_volume", 0.0)
    last = None
    for _ in range(12):
        ui.app.sounds.play("page_turn")
        assert sounds[-1] is not last
        last = sounds[-1]


# -- energy background ------------------------------------------------------------------
def test_energy_follows_the_screen_and_settings(ui, comic_folder):
    energy = ui.window.findChild(QObject, "energy")
    assert not energy.property("shown")  # no graphics card here: plain backdrop, nothing moving
    assert not energy.property("moving")
    strength = energy.property("strength")
    ui.read(comic_folder)
    wait(800)
    assert energy.property("strength") < strength
    ui.app.settings.set_value("energy_enabled", False)
    ui.app.settings.set_value("energy_intensity", 9)
    ui.app.settings.set_value("energy_speed", -1)
    assert ui.app.settings.value("energy_intensity") == 1.0
    assert ui.app.settings.value("energy_speed") == 0.0


def test_energy_stays_awake_when_motion_is_switched(ui):
    energy = ui.window.findChild(QObject, "energy")
    ui.app.settings.set_value("reduce_motion", True)  # while it is still waking up
    assert energy.property("activation") == 1
    for reduce in (False, True, False, True, True, False):
        ui.app.settings.set_value("reduce_motion", reduce)
        wait(60)
        assert energy.property("activation") == 1


def test_screens_end_fully_visible(ui, comic_folder):
    add(ui, comic_folder)
    ui.app.library.select(0)
    wait(500)
    screens = ui.window.findChild(QObject, "libraryScreen").parentItem()
    assert screens.property("opacity") == 1 and screens.property("scale") == 1


def test_book_page_flips_and_opens_at_the_cover(ui, comic_folder, make_zip):
    ui.app.settings.set_value("cover_alone", False)
    add(ui, comic_folder)
    assert ui.app.library.property("detail")["back"] == ""  # none in the files, so one is made
    ui.app.importer.edit(1)
    wait_until(lambda: ui.app.importer.property("state") == "review")
    ui.app.importer.property("organizer").setBack(4)
    ui.app.importer.save(False)
    assert "/back/" in ui.app.library.property("detail")["back"]
    assert ui.app.loader.cover(1, back=True).width > 0
    wait_until(lambda: ui.screen == "details")
    wait(1200)
    ui.app.library._service.save_position(1, 3, False)
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "flipButton"), "clicked")
    wait(900)
    assert ui.window.findChild(QObject, "detailsScreen").property("flip") == 180
    QTest.mouseClick(ui.window, Qt.LeftButton, Qt.NoModifier, QPoint(300, 300))
    wait_until(lambda: ui.screen == "reader")
    assert ui.label == "1 / 5"
    ui.app.reader.close()
    assert ui.app.library._service.open(1)[1] == 3
    ui.app.library.read(1)
    wait_until(lambda: ui.screen == "reader")
    assert ui.label == "3–4 / 5"
    ui.app.reader.close()
    add(ui, make_zip([("1.png", image_bytes())], "One.cbz"))
    assert ui.app.library.property("detail")["back"] == ""


def test_book_glides_between_cover_and_spread(ui, comic_folder):
    ui.read(comic_folder)
    wait(1200)
    body = next(c for c in ui.book.childItems() if c.property("restShift") is not None)
    for delta in (1, -1):
        seen = [body.property("shift")]
        QMetaObject.invokeMethod(ui.book, "turn", Q_ARG("QVariant", delta))
        for _ in range(60):
            wait(8)
            seen.append(body.property("shift"))
        whole = abs(seen[-1] - seen[0])
        assert whole > 50
        assert sum(abs(b - a) > 0 for a, b in zip(seen, seen[1:])) > 3  # several steps, no jump
        assert max(abs(b - a) for a, b in zip(seen, seen[1:])) < whole * 0.6


def test_bookmark_ribbon_returns_to_the_saved_place(ui, tmp_path):
    folder = tmp_path / "Long"
    folder.mkdir()
    for n in range(12):
        (folder / f"{n:02}.png").write_bytes(image_bytes())
    add(ui, folder)
    library = ui.app.library
    library._service.save_position(1, 7, False)
    library.refresh()
    wait(300)
    assert ui.window.findChild(QObject, "detailsRibbon").property("visible")
    library.readCover(1)
    wait_until(lambda: ui.screen == "reader")
    wait(1000)
    ui.turn(1)  # looking around keeps the bookmark
    wait(600)
    library.flush()
    assert library._service.open(1)[1] == 7
    ui.turn(-1)
    ribbon = ui.window.findChild(QObject, "readerRibbon")
    wait_until(lambda: ribbon.property("visible"))
    QMetaObject.invokeMethod(ribbon, "clicked")
    wait_until(lambda: ui.label == "8–9 / 12")
    wait(300)
    ui.turn(1)
    assert ui.label == "10–11 / 12"
    ui.turn(-1)
    assert ui.label == "8–9 / 12"
    QMetaObject.invokeMethod(ui.window, "closeComic")
    wait_until(lambda: ui.screen == "details")


def test_credits_are_shown_and_can_be_corrected(ui, comic_folder):
    (comic_folder / "ComicInfo.xml").write_text("<ComicInfo><Writer>Jane Doe</Writer></ComicInfo>")
    add(ui, comic_folder)
    credits = ui.app.credits
    wait_until(lambda: credits.property("items"))
    assert credits.property("items") == [{"role": "Writer", "names": "Jane Doe"}]
    credits.save("Writer: Al Fox")
    ui.app.library.select(0)
    ui.app.library.select(1)
    assert credits.property("text") == "Writer: Al Fox"


def test_extra_pages_are_reviewed_and_left_out(ui, comic_folder):
    (comic_folder / "zWater.png").write_bytes(image_bytes(color="red"))
    for n, name in enumerate((1, 2, 3, 10, 11)):
        (comic_folder / f"page{name}.png").write_bytes(image_bytes(color=(n * 30, 0, 90)))
    ui.app.importer.open_path(str(comic_folder))
    wait_until(lambda: ui.app.importer.property("state") == "review")
    wait(400)
    extras, organizer = ui.app.extras, ui.app.importer.property("organizer")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "findExtras"), "clicked")
    wait_until(lambda: extras.property("state") == "done")
    dialog = ui.window.findChild(QObject, "extrasDialog")
    wait_until(lambda: dialog.property("opened"))
    source = extras.property("pages")[-1]["source"]
    chosen = extras.property("chosen")
    extras.toggle(source)
    assert extras.property("chosen") == chosen - 1
    extras.toggle(source)
    before = organizer.property("count")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "leaveOutButton"), "clicked")
    wait(400)
    assert organizer.property("count") == before - chosen and extras.property("count") == 0
    organizer.undo()
    assert organizer.property("count") == before and extras.property("count") == chosen
    ui.app.importer.cancel()
    assert extras.property("state") == "idle"


def _books(make_zip, count=3):
    return make_zip(
        [(f"Set/Bat {b:03}/{n}.png", image_bytes(color=(b * 60, n * 20, 9))) for b in range(1, count + 1) for n in range(9)],
        "Bat set.zip",
    )


def test_books_in_one_file_become_a_series(ui, make_zip):
    path = _books(make_zip)
    ui.app.importer.open_path(str(path))
    wait_until(lambda: ui.app.importer.property("state") == "review")
    assert ui.app.importer.property("books") == 3 and ui.app.importer.property("separate")
    ui.app.importer.save(False)
    lib = ui.app.library
    wait_until(lambda: ui.screen == "library")
    assert lib.property("inSeries") and lib.property("heading") == "Bat"
    assert [i.title for i in lib._model.comics] == ["Bat 1", "Bat 2", "Bat 3"]
    wait(300)
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "seriesBack"), "clicked")
    wait(100)
    (item,) = lib._model.comics
    assert item.title == "Bat" and len(item.books) == 3 and item.comic.title == "Bat 1"
    # opening the series, then its second book, reads only that book
    ui.window.findChild(QObject, "comicGrid").forceActiveFocus()
    ui.key(Qt.Key.Key_Return)
    assert lib.property("inSeries") and lib.property("count") == 3
    second = lib._model.comics[1].comic.id
    lib.select(second)
    wait_until(lambda: ui.screen == "details")
    assert lib.property("detail")["location"].endswith("Bat set.zip") and lib.property("detail")["books"] == 0
    lib.read(second)
    wait_until(lambda: ui.screen == "reader")
    assert ui.app.reader.property("pageCount") == 9
    ui.app.reader.close()
    wait(300)
    # the same file is not added twice, and one book can be edited
    ui.app.importer.open_path(str(path))
    assert "already" in lib.property("notice")
    ui.app.importer.edit(second)
    wait_until(lambda: ui.app.importer.property("state") == "review")
    assert ui.app.importer.property("books") == 0
    ui.app.importer.save(False)
    lib.select(0)
    wait(100)
    assert lib.property("inSeries")
    lib.setProperty("category", "reading")
    assert [i.title for i in lib._model.comics] == ["Bat 2"]


def test_separating_a_comic_keeps_its_place(ui, make_zip):
    ui.app.importer.open_path(str(_books(make_zip)))
    wait_until(lambda: ui.app.importer.property("state") == "review")
    ui.app.importer.setProperty("separate", False)
    ui.app.importer.save(False)
    lib, service = ui.app.library, ui.app.library._service
    whole = lib.property("selectedId")
    assert lib.property("detail")["books"] == 3 and lib.property("detail")["pages"] == 27
    service.open(whole)
    service.save_position(whole, 12, False)
    service.toggle_bookmark(whole, [10])
    service.set_favorite(whole, True)
    lib.splitSelected()
    books = [i.comic for i in lib._model.comics]
    assert [b.page_count for b in books] == [9, 9, 9] and all(b.favorite for b in books)
    assert [b.progress.completed for b in books] == [True, False, False]
    assert books[1].progress.current_page == 3 and books[2].progress.last_opened_at is None
    assert [m.page for m in service.bookmarks(books[1].id)] == [1]
    assert all(b.cover is not None for b in books) and whole not in [b.id for b in books]


def test_home_page(ui, make_zip, comic_folder):
    ui.read(comic_folder)
    ui.turn(1)
    ui.app.reader.close()
    ui.app.importer.open_path(str(_books(make_zip)))
    wait_until(lambda: ui.app.importer.property("state") == "review")
    ui.window.setProperty("atHome", True)
    ui.app.importer.save(False)
    lib = ui.app.library
    assert ui.screen == "library" and lib.property("inSeries")  # the new series, not home
    wait(300)
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "homeItem"), "clicked")
    wait(400)
    assert ui.screen == "start" and not lib.property("inSeries")
    title = ui.window.findChild(QObject, "startTitle")
    assert title.property("text") == "My Comic"
    ui.key(Qt.Key.Key_Right)
    assert title.property("text") == "Bat 1"
    hero = ui.window.findChild(QObject, "startHero")
    assert hero.property("shown") == ui.app.library.property("home")[1]["id"]
    ui.key(Qt.Key.Key_Return)
    assert ui.screen == "details" and lib.property("detail")["title"] == "Bat 1"
    ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "start" and title.property("text") == "Bat 1"
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "startRead"), "clicked")
    wait_until(lambda: ui.screen == "reader")
    wait(300)
    assert ui.app.reader.property("title") == "Bat 1"
    ui.app.reader.close()
    lib.select(0)
    wait(100)
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "allComics"), "clicked")
    wait(100)
    assert ui.screen == "library" and lib.property("count") == 2
    ui.window.findChild(QObject, "comicGrid").forceActiveFocus()
    ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "start"
    ui.window.resize(660, 500)
    wait(200)
    assert ui.window.findChild(QObject, "allComics").property("visible")


def test_the_gateway_tiles_lead_everywhere(ui, comic_folder):
    add(ui, comic_folder)
    lib = ui.app.library
    lib.read(lib.property("home")[0]["id"])
    wait_until(lambda: ui.screen == "reader")
    ui.app.reader.close()
    lib.select(0)
    ui.window.setProperty("atHome", True)
    wait(300)
    assert ui.screen == "start"

    def press(name):
        QMetaObject.invokeMethod(ui.window.findChild(QObject, name), "clicked")
        wait(150)

    reading = ui.window.findChild(QObject, "startReading")
    assert lib.property("reading") == 1 and "1 in progress" in reading.property("detail")
    press("startReading")
    assert ui.screen == "library" and lib.property("category") == "reading" and lib.property("count") == 1
    ui.window.setProperty("atHome", True)
    wait(150)
    press("startServers")  # no servers yet: offers to add one
    assert ui.window.findChild(QObject, "addServerDialog").property("opened")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "addServerDialog"), "close")
    wait(150)
    press("startDownloads")
    assert ui.window.findChild(QObject, "downloadsPanel").property("visible")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "downloadsPanel"), "close")
    wait(150)
    press("startDiscover")
    assert ui.screen == "discover"
    ui.window.setProperty("atDiscover", False)
    wait(150)
    ui.window.resize(1280, 800)
    wait(200)
    assert ui.window.findChild(QObject, "startPortal").property("visible")
    ui.window.resize(760, 520)
    wait(200)
    assert not ui.window.findChild(QObject, "startPortal").property("visible")  # no room: words and tiles only
    assert ui.window.findChild(QObject, "startDock").property("visible")


def test_find_it_elsewhere(ui, comic_folder):
    add(ui, comic_folder)
    lib = ui.app.library
    lib.select(lib.property("home")[0]["id"])
    wait(300)
    assert ui.screen == "details"
    detail = lib.property("detail")
    assert detail["lookFor"] == "My Comic"
    headings = [g["heading"] for g in detail["elsewhere"]]
    assert headings == ["Borrow it free from your library", "Read or buy it", "In a comic shop"]
    button = ui.window.findChild(QObject, "findElsewhere")
    assert button.property("visible")
    QMetaObject.invokeMethod(button, "clicked")
    wait(300)
    dialog = ui.window.findChild(QObject, "elsewhereDialog")
    assert dialog.property("opened")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "elsewhereDiscover"), "clicked")
    wait(400)
    assert ui.screen == "discover" and ui.app.discover.property("query") == "My Comic"
    assert ui.window.findChild(QObject, "discoverSearch").property("text") == "My Comic"


def test_a_password_over_http_is_warned_about(ui):
    dialog = ui.window.findChild(QObject, "addServerDialog")
    QMetaObject.invokeMethod(dialog, "start")
    wait(200)
    warning = ui.window.findChild(QObject, "plainHttpWarning")
    dialog.setProperty("address", "http://192.168.1.20:5000/api/opds/abc")
    wait(50)
    assert not warning.property("visible")  # no password yet
    dialog.setProperty("password", "s3cret")
    wait(50)
    assert warning.property("visible")
    dialog.setProperty("address", "https://comics.example.com/opds")
    wait(50)
    assert not warning.property("visible")


def test_watch_folders_add_new_comics_once(ui, make_zip, tmp_path):
    import os
    import time

    watched = tmp_path / "Watched"
    (watched / "Series").mkdir(parents=True)
    comic = make_zip([(f"p{n}.png", image_bytes(color=(n * 40, 30, 90))) for n in range(3)], "Saga 1.cbz")
    target = watched / "Series" / "Saga 1.cbz"
    comic.replace(target)
    past = time.time() - 120
    os.utime(target, (past, past))  # copied a while ago, so it has settled
    lib, watch = ui.app.library, ui.app.watch
    before = lib.property("total")
    watch.addFolder(QUrl.fromLocalFile(str(watched)))
    wait_until(lambda: lib.property("total") == before + 1, 10000)
    wait_until(lambda: not watch.property("checking"))
    assert "Added 1 new comic" in watch.property("note")
    assert watch.property("folders") == [str(watched.resolve())]

    watch.checkNow()  # nothing new
    wait_until(lambda: not watch.property("checking"))
    assert lib.property("total") == before + 1 and watch.property("note") == "Up to date."

    lib.select(lib.property("home")[0]["id"])
    wait(200)
    QMetaObject.invokeMethod(lib, "removeSelected")  # the user removes it from the library
    wait(300)
    assert lib.property("total") == before
    watch.checkNow()
    wait_until(lambda: not watch.property("checking"))
    assert lib.property("total") == before  # removed comics stay removed


def test_settings_studio(ui, comic_folder):
    add(ui, comic_folder)
    ui.app.library.select(0)
    wait(200)
    studio = ui.window.findChild(QObject, "settingsScreen")
    QMetaObject.invokeMethod(studio, "open")
    wait(500)
    book = ui.window.findChild(QObject, "previewBook")
    preview = ui.app.preview
    assert ui.app.engine.urlInterceptors()  # the interface stays offline
    assert book is not None and preview.property("pageCount") == 8 and not ui.app.reader.property("isOpen")
    # the preview is the real book: it follows the settings
    assert preview.property("pageLabel") == "1 / 8"
    ui.app.settings.set_value("cover_alone", False)
    assert preview.property("pageLabel") == "1\u20132 / 8"
    ui.app.settings.set_value("page_mode", "single")
    assert preview.property("singlePage") and preview.property("pageLabel") == "1 / 8"
    reset = ui.window.findChild(QObject, "resetSection")
    assert reset.property("visible")
    QMetaObject.invokeMethod(reset, "clicked")
    assert ui.app.settings.value("page_mode") == "double" and ui.app.settings.value("cover_alone")
    assert not reset.property("visible")
    for name in ("turn", "sound", "look", "library", "storage", "keys", "about", "turn"):
        studio.setProperty("section", name)
        wait(120)
    studio.setProperty("section", "about")
    assert ui.window.findChild(QObject, "maker") is not None
    studio.setProperty("section", "turn")
    wait(120)
    assert ui.window.findChild(QObject, "settingsTitle").property("text") == "Page turn"
    before = preview.property("spreadIndex")
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "previewTurn"), "clicked")
    wait(500)
    assert preview.property("spreadIndex") == before + 1
    assert ui.app.library._position is None  # trying pages is not reading
    ui.window.resize(660, 500)
    wait(200)
    ui.key(Qt.Key.Key_Escape)
    wait(300)
    assert not studio.property("shown") and not preview.property("isOpen") and ui.screen == "library"


def test_quick_settings_while_reading(ui, comic_folder):
    ui.read(comic_folder)
    quick = ui.window.findChild(QObject, "quickSettings")
    QMetaObject.invokeMethod(quick, "open")
    wait(400)
    ui.app.settings.set_value("page_mode", "single")
    assert ui.app.reader.property("singlePage") and ui.screen == "reader"
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "allSettings"), "clicked")
    wait(600)
    studio = ui.window.findChild(QObject, "settingsScreen")
    assert studio.property("shown") and not quick.property("opened")
    ui.key(Qt.Key.Key_Escape)
    wait(400)
    assert ui.screen == "reader" and not studio.property("shown")
    ui.key(Qt.Key.Key_Right)  # the keys work in the comic again
    assert ui.label == "2 / 5"


def test_start_screen_is_remembered(qt, tmp_path, comic_folder):
    ui = Ui(tmp_path / "data")
    add(ui, comic_folder)
    ui.app.settings.set_value("start_screen", "library")
    ui.window = None
    ui.app.shutdown()
    app = Application(tmp_path / "data")
    assert app.load()
    assert app.engine.rootObjects()[0].property("currentScreen") == "library"
    app.shutdown()


def test_discover_asks_before_going_online(ui):
    assert ui.screen == "home"
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "homeDiscover"), "clicked")
    wait(300)
    assert ui.screen == "discover" and ui.app.discover.property("state") == "idle"
    assert ui.window.findChild(QObject, "discoverOffline").property("visible")
    ui.app.discover.load()  # does nothing while the internet is off
    assert ui.app.discover.property("state") == "idle"
    ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "home"


def test_metron_suggestions_need_approval(ui, comic_folder):
    from riftpanel.core.domain.metron import Candidate, IssueFacts

    add(ui, comic_folder)
    metron, lib = ui.app.metron, ui.app.library
    comic_id = lib.property("selectedId")
    metron.saveToken("bad token")  # spaces: refused, nothing saved
    assert not metron.property("hasToken")
    metron.saveToken("abc123")  # the internet is off, so it is only saved
    assert metron.property("hasToken") and "abc123" not in (ui.app.secrets._path.read_text())
    facts = IssueFacts(7, "My Series", 2, 1990, "4", "1990-05-01", "Pub", "A story.", ("One",),
                       (("Writer", ("Ann Writer",)),), "https://metron.cloud/issue/x/")
    service = metron._service
    service.search = lambda series, number, year, cancelled=None: [Candidate(7, "My Series", 2, 1990, "4", "1990-05-01")]
    service.issue = lambda issue_id, cancelled=None: facts
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "metronLookup"), "clicked")
    wait(200)
    assert metron.property("form")["series"]
    metron.search("My Series", "4", "")
    wait_until(lambda: metron.property("state") == "results")
    metron.pick(7)
    wait_until(lambda: metron.property("state") == "suggest")
    rows = {r["key"]: r for r in metron.property("rows")}
    assert rows["title"]["chosen"] is False  # it already has a title: only with a tick
    assert rows["series"]["chosen"] and rows["credits"]["chosen"]  # empty: filled in
    metron.toggle("description")
    metron.toggle("description")
    metron.apply()
    detail = lib.property("detail")
    assert detail["series"] == "My Series" and detail["issue"] == "4" and detail["title"] == "My Comic"
    assert [c["names"] for c in ui.app.credits.property("items")] == ["Ann Writer"]
    metron.removeToken()
    assert not metron.property("hasToken")


def test_pages_read_show_on_home(ui, comic_folder):
    lib = ui.app.library
    assert lib.property("stats")["anything"] is False
    ui.read(comic_folder)
    ui.turn(1)   # the cover: 1 page
    ui.turn(1)   # a spread: 2 pages
    ui.turn(-1)  # going back reads nothing new
    ui.app.reader.close()
    wait_until(lambda: lib.property("stats")["pagesToday"] == 3)
    stats = lib.property("stats")
    assert stats["streak"] == 1 and stats["week"][-1] == 3 and len(stats["days"]) == 7
    for _ in range(3):
        if ui.screen != "start":
            ui.key(Qt.Key.Key_Escape)
    assert ui.screen == "start"
    strip = ui.window.findChild(QObject, "startStats")
    assert strip is not None and strip.property("visible")


def test_webtoon_scrolls_and_can_be_read_as_a_book(ui, tmp_path):
    folder = tmp_path / "Tall Tale"
    folder.mkdir()
    for n in range(4):
        (folder / f"{n:02d}.png").write_bytes(image_bytes(size=(80, 300), color=(n * 50, 40, 120)))
    ui.read(folder)
    reader = ui.app.reader
    strip = ui.window.findChild(QObject, "webtoonView")
    assert reader.property("webtoon") and strip.property("visible")
    assert not ui.book.property("visible") and reader.property("pageLabel") == "1 / 4"
    for _ in range(30):  # scrolling down moves the reading place
        if reader.property("pageLabel") != "1 / 4":
            break
        ui.key(Qt.Key.Key_Space)
    assert reader.property("pageLabel") == "2 / 4"
    ui.key(Qt.Key.Key_End)
    wait_until(lambda: reader.property("pageLabel") == "4 / 4")
    ui.key(Qt.Key.Key_Home)
    wait_until(lambda: reader.property("pageLabel") == "1 / 4")
    ui.key(Qt.Key.Key_Right)
    wait_until(lambda: reader.property("pageLabel") == "2 / 4")

    ui.app.library.setLayout(reader.property("comicId"), "book")  # the reader's own choice
    wait(300)
    assert not reader.property("webtoon") and ui.book.property("visible")
    assert reader.property("pageLabel").startswith("2")  # still on the same page
    ui.app.library.setLayout(reader.property("comicId"), "")
    wait(300)
    assert reader.property("webtoon") and reader.property("ownLayout") == ""


def test_progress_is_shared_with_the_server_the_comic_came_from(ui, comic_folder):
    from riftpanel.core.application.services.download_queue import DONE, Job
    from riftpanel.core.application.services.download_sources import locked_address, server_key
    from riftpanel.core.domain.sync import Place

    class FakeSync:
        def __init__(self):
            self.sent, self.there = [], None

        def send(self, book, place, pages, cancelled):
            self.sent.append((book.book, place, pages))

        def fetch(self, book, pages, cancelled):
            return self.there

    app, lib = ui.app, ui.app.library
    fake = FakeSync()
    app.sync._service = fake
    app.settings.set_value("internet_enabled", True)
    ui.read(comic_folder)
    comic_id = app.reader.property("comicId")
    url = "https://nas/komga/opds/v1.2/books/0B1/file/My.cbz"
    job = Job("j1", server_key("srv", url), "My Comic", state=DONE, comic_id=comic_id, secret=locked_address(url))
    app.sync.link(job, comic_id)  # as when a server download joins the library

    ui.turn(1)  # to page 2 of 5
    app.reader.close()
    wait_until(lambda: fake.sent)
    assert fake.sent[-1][0] == "0B1" and fake.sent[-1][1].page >= 1 and fake.sent[-1][2] == 5

    fake.there = Place(2, False)  # read further on the server
    app.sync._asked.clear()  # it asks about one comic at most once a minute
    lib.select(0)
    lib.select(comic_id)
    wait_until(lambda: lib.property("detail").get("page") == 3)  # page 3 of 5: where the server said
    assert "got further" in lib.property("notice")

    app.settings.set_value("sync_progress", False)  # switched off: nothing more is sent
    before = len(fake.sent)
    lib.setCompleted(True)
    wait(3500)
    assert len(fake.sent) == before
