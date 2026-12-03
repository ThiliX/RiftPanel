<p align="center"><img src="src/riftpanel/resources/icons/riftpanel.svg" width="96" alt="RiftPanel logo"></p>

# RiftPanel

**Stories Beyond Reality.**

RiftPanel is a Windows desktop comic reader that feels like holding a real book. Pages bend, cast shadows and follow your mouse as you turn them.

> **Status:** version 1.3.0. See the [changelog](CHANGELOG.md) and [roadmap](ROADMAP.md).

## What works today

- Opens image folders, CBZ files and ZIP files (JPG, PNG, WEBP)
- Opens on a home page with the book you are reading and what to read next
- Separates a file or folder of several books, and shows a series under its first cover
- Finds ads, scanner logos and repeated pages for you to review and leave out
- Reads who made a comic, on your PC, and lets you correct it
- Saves comics in a library with covers, search, status filter, sorting, favorites and collections
- Zoom up to 500% and drag to look around
- Bookmarks with notes
- A reading direction for each comic, or one default for all
- Remembers where you stopped, even after closing the app
- Finds comics again after you move their files
- Puts pages in the right order (`page2` before `page10`) and points out anything unclear
- Two-page and one-page reading, left to right or right to left
- A page organizer: drag pages, rotate or leave them out, pick a cover, undo, and edit comic details
- A GPU page curl you can drag from either corner, with a simpler fold when no GPU is available, or no animation at all
- Page-turn, open, close and bookmark sounds
- A moving reality-energy background with brightness and speed controls, or none at all
- Settings for cover size, reduced motion, memory use, saved previews and missing files
- Never changes your comic files, and never unpacks archives to disk

## Screenshots

![Welcome screen with purple-blue energy strands over a galaxy](docs/screenshots/welcome.jpg)

| Library | Reader |
|---|---|
| ![Library with ten comic covers](docs/screenshots/library.jpg) | ![An open comic showing two pages](docs/screenshots/reader.jpg) |

| Page turn | Page organizer |
|---|---|
| ![A page curling as it turns](docs/screenshots/page-turn.jpg) | ![Arranging the pages of a comic](docs/screenshots/organizer.jpg) |

The comics shown are demo art made for these pictures.

## Install and run

### Windows installer

Build it as described under [Development](#development), then open the `.msi` file. It installs for you only and does not need administrator rights. The installer is not digitally signed, so Windows may warn you before it runs. Uninstalling keeps your library.

The `.zip` file holds the same app without installing: unpack it and open `RiftPanel.exe`.

### From source

You need Windows 10 or 11 and Python 3.11 or newer.

```powershell
git clone https://github.com/ThiliX/RiftPanel.git
cd RiftPanel
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m riftpanel
```

Open a comic straight away with `.venv\Scripts\python -m riftpanel "C:\path\to\comic.cbz"`.

If your antivirus inspects secure traffic, pip may report a certificate error. Set the `PIP_CERT` environment variable to a file that includes your antivirus certificate, then install again.

## Controls

| Action | How |
| --- | --- |
| Turn the page | Arrow keys, click a side, drag a page, or the on-screen arrows |
| First or last page | Home, End |
| Zoom | + and -, Ctrl+mouse wheel, or the on-screen buttons |
| Reset zoom | 0 |
| Look around when zoomed | Drag, mouse wheel, or up and down arrows |
| Add or remove a bookmark | B |
| Full screen | F |
| Hide controls | H |
| Leave full screen, close the comic, or return to the library | Esc |
| Choose a comic in the library | Arrow keys, then Enter |

In the page organizer: arrow keys select, Ctrl+arrow moves a page, R rotates, C sets the cover, Delete leaves a page out, Ctrl+Z undoes.

In right-to-left comics, the left side and left arrow move forward.

## Development

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python tools\make_sample_comic.py sample_comics
```

Run `tools/build_shaders.py` (with the virtual environment active) after editing a shader, `tools/build_sounds.py` to regenerate the made sounds, and `tools/cut_page_turns.py` to cut page turns from a recording.

Build the Windows app with Python 3.11 or 3.12. The results go in `dist`.

```powershell
.venv\Scripts\python -m pip install -e ".[package]"
.venv\Scripts\python packaginguild.py
```

Built with Python, PySide6 (Qt Quick and QML), Pillow and pytest. [ARCHITECTURE.md](ARCHITECTURE.md) explains how it fits together.

## Contributing

Keep `core/` free of Qt, keep logic out of QML, add tests for behaviour changes, and run the full test suite before opening a pull request.

## Credits

These sounds are edited recordings under the Pixabay Content License:

- Page turns: ["Book Page Turn"](https://pixabay.com/sound-effects/book-page-turn-104314/) by Kodack (Freesound)
- Opening a comic: ["Flipping book pages #2"](https://pixabay.com/sound-effects/flipping-book-pages-2-53725/) by SoundsForHim (Freesound)
- Closing a comic: ["One page book flip"](https://pixabay.com/sound-effects/one-page-book-flip-101928/) by Zyanya (Freesound)

## License

Copyright (C) 2026 ThiliX. RiftPanel is free software under the [GNU General Public License, version 3](LICENSE), with no warranty. The recorded sounds and bundled software keep their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md).
