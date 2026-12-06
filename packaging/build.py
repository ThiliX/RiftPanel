"""Build the Windows app: dist/RiftPanel (a folder), a ZIP of it, and an MSI installer.

    .venv\Scripts\python packaging\build.py

Needs the "package" extra, installed with the exact versions in packaging/constraints.txt:
    python -m pip install -e ".[dev,package]" -c packaging/constraints.txt
The MSI step uses msilib, so run it with Python 3.11 or 3.12.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from riftpanel import __version__  # noqa: E402

WORK = ROOT / "build"
DIST = ROOT / "dist"
APP = DIST / "RiftPanel"


def make_icon() -> None:
    import io

    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication([])
    image = QImage(256, 256, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    QSvgRenderer(str(ROOT / "src/riftpanel/resources/icons/riftpanel.svg")).render(painter)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    Image.open(io.BytesIO(bytes(buffer.data()))).save(
        WORK / "riftpanel.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)]
    )
    del app


def make_version_file() -> None:
    numbers = tuple(int(n) for n in __version__.split(".")) + (0,)
    strings = {
        "FileDescription": "RiftPanel", "FileVersion": __version__, "InternalName": "RiftPanel",
        "OriginalFilename": "RiftPanel.exe", "ProductName": "RiftPanel", "ProductVersion": __version__,
    }
    table = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in strings.items())
    (WORK / "version.txt").write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0,"
        " OS=0x40004, fileType=1, subtype=0, date=(0, 0)), kids=[StringFileInfo([StringTable('040904B0',"
        f" [{table}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])",
        "utf-8",
    )


def main() -> None:
    WORK.mkdir(exist_ok=True)
    make_icon()
    make_version_file()
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
         "--distpath", str(DIST), "--workpath", str(WORK / "pyinstaller"),
         str(ROOT / "packaging/riftpanel.spec")],
        check=True,
    )
    name = f"RiftPanel-{__version__}-windows-x64"
    shutil.make_archive(str(DIST / name), "zip", DIST, "RiftPanel")

    from make_msi import build_msi

    build_msi(APP, DIST / f"{name}.msi", __version__, WORK / "riftpanel.ico")
    for file in sorted(DIST.glob(f"{name}.*")):
        print(f"{file.name}: {file.stat().st_size / 1048576:.1f} MB")


if __name__ == "__main__":
    main()
