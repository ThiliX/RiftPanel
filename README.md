<p align="center"><img src="src/riftpanel/resources/icons/riftpanel.svg" width="96" alt="RiftPanel logo"></p>

# RiftPanel

**Stories Beyond Reality.** A Windows comic reader that feels like holding a real book.

![Home: the comic you are reading glows inside an energy sphere, with a tile for every part of the app](docs/screenshots/home.jpg)

| Reader | Library |
|---|---|
| ![Two pages of an open comic](docs/screenshots/reader.jpg) | ![A library of ten comic covers](docs/screenshots/library.jpg) |

The comics shown are demo art made for these pictures.

## Features

- Opens image folders and CBZ, ZIP, CBR and RAR files
- Pages that bend and turn like paper, with sounds, in one-page or two-page view, left to right or right to left
- Webtoon mode: tall-strip comics scroll as one long page
- A library with series, collections, favorites, bookmarks and your reading place, and watch folders that add new comics on their own
- Reading stats on Home: your streak, pages this week and comics finished
- Discover free comics you may legally download, and find others to borrow from your library or buy
- Connects to your own Komga, Kavita or Calibre server, and shares your reading place with Komga and Kavita
- Internet features stay off until you turn them on. See [privacy](PRIVACY.md)

## Install

Download the `.msi` installer or the `.zip` from [Releases](https://github.com/ThiliX/RiftPanel/releases). The installer is not signed, so Windows may warn you first. Opening CBR and RAR files needs Windows 11.

From source, with Python 3.11 or newer:

```powershell
git clone https://github.com/ThiliX/RiftPanel.git
cd RiftPanel
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m riftpanel
```

## Controls

| Action | How |
|---|---|
| Turn the page | Arrow keys, click a side, or drag a corner |
| Zoom | Mouse wheel, or + and - (in a webtoon, Ctrl and the wheel) |
| Scroll a webtoon | Mouse wheel, Space, Page Up and Page Down |
| Bookmark | B |
| Full screen | F |
| Go back | Esc, or the mouse's back button |

Everything else, with pictures, is in the [user guide](docs/user-guide.md).

## More

[User guide](docs/user-guide.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Architecture](ARCHITECTURE.md) · [Privacy](PRIVACY.md)

Run the tests with `.venv\Scripts\python -m pytest`. Release builds use the exact library versions in [packaging/constraints.txt](packaging/constraints.txt): install with `-c packaging\constraints.txt`, then run `.venv\Scripts\python packaging\build.py`.

## Credits and license

Created by Thilina Wickramanayake ([ThiliX](https://github.com/ThiliX)). Sounds are edited recordings from Pixabay; see [third-party notices](THIRD_PARTY_NOTICES.md).

Free software under the [GNU General Public License, version 3](LICENSE), with no warranty.
