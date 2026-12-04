# Third-party notices

RiftPanel's own code and artwork are under the GNU General Public License,
version 3 ([LICENSE](LICENSE)). The parts below keep their own licenses.
The full license texts are in the `licenses` folder. In the installed app,
that folder is inside `_internal`.

| Part | Used for | License |
|---|---|---|
| Qt 6.12.1 and PySide6/Shiboken 6.12.1 | Windows, graphics and sound | LGPL-3.0 or GPL-3.0 |
| Qt Shader Tools 6.12.1 | Graphics effects | GPL-3.0 |
| Pillow 13.0.0 and its image libraries | Reading images | MIT-CMU and others, see `Pillow.txt` |
| Python 3.11.4 and its bundled libraries | Running the app | PSF and others, see `Python.txt` |
| PyInstaller 6.22.3 start-up program | Packaging | GPL-2.0 or later, with an exception that allows any app to use it |
| Microsoft Visual C++ runtime | Running the app | Microsoft redistributable terms |
| "Book Page Turn" | Page-turn sounds | Pixabay Content License |
| "Flipping book pages #2" | Opening and bookmark sounds | Pixabay Content License |
| "One page book flip" | Closing sound | Pixabay Content License |

## Source code

- Qt: https://download.qt.io/archive/qt/6.12/6.12.1/
- PySide6 and Shiboken: https://download.qt.io/official_releases/QtForPython/pyside6/
- Pillow: https://github.com/python-pillow/Pillow
- Python: https://www.python.org/downloads/release/python-3114/
- RiftPanel: https://github.com/ThiliX/RiftPanel

Qt is included as separate DLL files, unmodified, so you can replace them with your own build.

## Sounds

These sounds are edited:

- Page turns: "Book Page Turn" by Kodack (Freesound), https://pixabay.com/sound-effects/book-page-turn-104314/
- Opening and bookmarks: "Flipping book pages #2" by SoundsForHim (Freesound), https://pixabay.com/sound-effects/flipping-book-pages-2-53725/
- Closing: "One page book flip" by Zyanya (Freesound), https://pixabay.com/sound-effects/one-page-book-flip-101928/

They are not covered by the GPL. Use them under the Pixabay Content License,
https://pixabay.com/service/license-summary/
That license does not allow sharing or selling a sound by itself, mostly unchanged.

## Name and logo

The GPL covers the code. It does not give permission to present a changed
version as the official RiftPanel.
