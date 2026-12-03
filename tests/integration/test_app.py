"""Drives the real QML interface in a hidden window, without a GPU."""

import pytest
from conftest import image_bytes
from PySide6.QtCore import Q_ARG, QEventLoop, QMetaObject, QObject, QPoint, Qt, QTimer, QUrl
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
    comic_folder.rename(tmp_path / "elsewhere")
    job.checkFiles()
    wait_until(lambda: not job.property("busy"))
    assert [m["id"] for m in job.property("missing")] == [1]


def test_previews_can_be_cleared(ui, comic_folder, tmp_path):
    open_organizer(ui, comic_folder)
    wait(500)
    job = ui.app.maintenance
    QMetaObject.invokeMethod(ui.window.findChild(QObject, "settingsPanel"), "open")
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


def test_screens_end_fully_visible(ui, comic_folder):
    add(ui, comic_folder)
    ui.app.library.select(0)
    wait(500)
    screens = ui.window.findChild(QObject, "libraryScreen").parentItem()
    assert screens.property("opacity") == 1 and screens.property("scale") == 1
