# PyInstaller recipe. Run through packaging/build.py.
import re
from pathlib import Path

ROOT = Path(SPECPATH).parent
PACKAGE = ROOT / "src/riftpanel"
WORK = ROOT / "build"

a = Analysis(
    [str(ROOT / "packaging/launch.py")],
    pathex=[str(ROOT / "src")],
    datas=[
        (str(PACKAGE / "desktop/qml"), "riftpanel/desktop/qml"),
        (str(PACKAGE / "desktop/shaders"), "riftpanel/desktop/shaders"),
        (str(PACKAGE / "resources"), "riftpanel/resources"),
        (str(ROOT / "licenses"), "licenses"),
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "licenses"),
    ],
    excludes=["tkinter", "pytest", "unittest", "PySide6.QtWidgets", "PySide6.QtWebEngineCore",
              "PySide6.QtPdf", "PySide6.QtCharts", "PySide6.Qt3DCore",
              # Never used, and OpenSSL 1.1 is not GPL-compatible. hashlib has its own SHA-256.
              "ssl", "_ssl", "_hashlib"],
)

# PyInstaller's Qt support bundles every QML module. Keep only what the app imports.
QML = re.compile(
    r"PySide6/qml/(QtQml|QtQuick/(Controls/(Basic|impl)|Dialogs|Layouts|Templates|Window|Effects)|"
    r"Qt/labs/folderlistmodel|QtCore)(/|$)|PySide6/qml/(QtQuick|QtQuick/Controls)/[^/]+$"
)
UNUSED = re.compile(
    r"Qt6?(WebEngine|WebView|WebChannel|WebSockets|Pdf|Charts|DataVis|Graphs|3D|Quick3D|Location|Positioning|Sensors|"
    r"Bluetooth|Nfc|Serial|RemoteObjects|Scxml|StateMachine|TextToSpeech|VirtualKeyboard|Multimedia(Quick|Widgets)|"
    r"SpatialAudio|Test|Sql|Designer|Help|QuickTest|QuickTimeline|QuickParticles|"
    r"QuickControls2(Fusion|Material|Universal|Imagine|FluentWinUI3|Windows))|"
    r"translations/|plugins/(sqldrivers|qmltooling|virtualkeyboard|position|sensors|geoservices|"
    r"webview|assetimporters|sceneparsers|renderers|geometryloaders|canbus|texttospeech|designer|networkinformation)|"
    r"opengl32sw|lib(crypto|ssl)-|qopensslbackend|qtvirtualkeyboard|(avcodec|avformat|avutil|swresample|swscale)-|ffmpegmediaplugin"
)


def wanted(entry):
    name = entry[0].replace("\\", "/")
    if "PySide6/qml/" in name and not QML.search(name):
        return False
    return not UNUSED.search(name)


a.binaries = [e for e in a.binaries if wanted(e)]
a.datas = [e for e in a.datas if wanted(e)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="RiftPanel", console=False, upx=False,
    icon=str(WORK / "riftpanel.ico"), version=str(WORK / "version.txt"),
)
COLLECT(exe, a.binaries, a.datas, name="RiftPanel", upx=False)
