# Architecture

| Layer | Folder | Job |
| --- | --- | --- |
| Domain | `core/domain` | Page order, spreads, data types. Plain Python. |
| Application | `core/application` | Use cases (importing, library) and the interfaces they need. |
| Infrastructure | `core/infrastructure` | Files, archives, images, caches, database, settings. |
| Presentation | `desktop` | View models, QML screens, shaders, sound. |

`bootstrap.py` connects the layers. Nothing in `core` may import Qt, and a test enforces this, so a future web app can reuse it.

## How a page reaches the screen

1. QML asks for `image://riftpanel/page/<session>/<index>` at the height it needs.
2. `PageImageProvider` runs on Qt's image thread and calls `PageLoader`.
3. `PageLoader` checks a 320 MB memory cache. If needed, it reads that single page and Pillow shrinks it to fit.
4. After each turn, worker threads prepare nearby pages: current, next, previous, then one more.

Three spreads stay loaded in QML, so a turn never decodes an image.

## Zoom

`BookView.qml` scales and moves the whole book, so page turns also work while zoomed. Only the open spread is decoded at the higher size (up to 4096 pixels tall); neighbours stay at normal size to limit memory.

## Page curl

`BookView.qml` tracks where the lifted corner is. `CurlSheet.qml` turns that into a fold line and curl radius. `page_curl.frag` wraps the sheet around a cylinder at the fold and adds light and shadow.

- Tracing pixels in a fragment shader gives correct overlap and smooth edges without a mesh.
- The corner is limited to where real paper could reach, so the page never tears off the spine.
- Clicks, keys and drags all move the same corner point.
- If the GPU or shader is unavailable, the same movement drives a 3D page fold.

Compiled `.qsb` shaders are committed, so users don't need the shader compiler.

## Page edits

`PageArrangement` (domain) holds the order, rotations, removed pages, cover and undo history. It refers to pages by their automatic position, so source files are never touched. `OrganizerViewModel` shows it to QML. Saving turns it into a comic marked `order_confirmed`, which must never be re-sorted.

The chosen cover is for the library picture; it does not move the page.

## Library

`LibraryService` holds the rules and talks to a `ComicRepository` interface. `SqliteComicRepository` is the only code with library queries. `browse()` in the domain does the filtering and sorting.

- The database is `library.db` in the app data folder. Schema changes are numbered, and an existing library is copied to `library.v<N>.bak` before an upgrade.
- If the library is damaged, RiftPanel leaves the file alone, starts with a temporary empty library and says that changes will not be saved.
- Comic files stay where they are. The library stores their location, page list and the checksum of each page.
- A moved comic is accepted if every saved page is there under the same file name. Page contents are not compared.
- Bookmarks belong to a page, not a page number, so they follow it when pages are rearranged. A bookmark on a left-out page is hidden until the page returns.
- A comic's reading direction is empty until chosen, which means it follows the app's default.
- Covers are read through `PageLoader`, like pages.
- Opening and finding comics happens on worker threads.

## Archive safety

Archives are never extracted. RiftPanel refuses unsafe paths, encrypted or duplicate entries, suspicious compression, and anything over its limits for file count, file size or total size. Reads are capped too, because stated sizes can lie. Only real JPG, PNG and WEBP data is decoded, up to 120 million pixels.

## Reality-energy background

`RealityEnergyBackground.qml` draws one shader (`reality_energy.frag`) behind all screens. Each screen only sets how strong it is and how far it reaches in. It updates 30 times a second, and stops while a page turns, when the window is inactive or minimized, when it is switched off, and with reduced motion. Without a graphics card a plain gradient is used. All shapes are computed, so there are no image assets. Colors live in `Theme.qml`; green is kept for small marks on selected things.

## CBR and RAR

`rar_source.py` reads RAR with Windows' own `tar.exe` (bsdtar), never another tar on the PATH. The listing is checked against the same limits as ZIP, then the comic is unpacked once into a cache folder in Temp; the four most recently used stay. Tests build stored RAR5 files with `tests/rar5.py`, because nothing free can write RAR.

## Internet

Everything online goes through `InternetService`, which asks one `QtTransport` for one request at a time. `qt_transport.py` is the only module that may open a connection, and a test enforces this.

- It is off until the user turns it on. Turning it off also stops requests that are running.
- `SERVICES` in `core/domain/network.py` lists every approved service. Addresses must be https, on a listed host, and are checked again after each redirect. A key is never sent on to another host.
- Windows' own security (Schannel) makes the connection, so OpenSSL is not needed. A bad certificate always stops it.
- Answers and downloads have size limits. Downloads are checked for size and checksum, and get their real name only when complete.
- Requests are paced per service, wait when asked to, and are tried three times at most.
- There are no cookies, no cache and no saved sign-ins.
- QML has no internet access at all (`local_only.py`), so an address inside a comic's data can't cause a request.
- Keys are locked with Windows data protection in `keys.json`. They only open for the same Windows user on the same PC.
- Discover's wider Internet Archive search (`archive_listing` in `core/domain/discover.py`) never trusts what an uploader typed. A result must be scanned by a library or museum (scanning centre and contributor set, no self-upload or lending collection), unrestricted, and every date on it, including any year in its title, must be public domain in the US (95 years, moving every 1 January). The item's own record is checked again before it downloads, also when a download continues after a restart.

## Windows package

`packaging/build.py` runs PyInstaller, leaves out unused Qt parts, and makes a ZIP and an MSI. `make_msi.py` (with `msi_screens.py`) writes the MSI with Python's own `msilib`, which Python 3.13 removed. The upgrade code in it must never change. Upgrades copy every file (`REINSTALLMODE=amus`) because Windows would otherwise skip unchanged files and then delete them with the old version.

## Known limits

- A wide image holding two pages is shrunk into one page slot.
- In one-page mode, going back plays the forward turn in reverse.
- The curl is 2.5D with no perspective.
- Zooming by touchscreen pinch is not supported.
- The installer is not digitally signed.
- The app has not been tested with a real screen reader.
- The background was measured on one PC only, not on slower graphics cards.
- Windows 10 has not been tested.
