# RiftPanel user guide

RiftPanel is a comic reader for Windows that feels like holding a real book. This guide walks through everything it can do, from adding your first comic to sharing your reading place with your own server.

The comics in these pictures are demo art made for this guide.

**Contents**

1. [Getting started](#1-getting-started)
2. [Adding comics](#2-adding-comics)
3. [Home](#3-home)
4. [Your library](#4-your-library)
5. [A comic's page](#5-a-comics-page)
6. [Reading](#6-reading)
7. [Webtoon mode](#7-webtoon-mode)
8. [Editing pages and details](#8-editing-pages-and-details)
9. [Watch folders](#9-watch-folders)
10. [Reading stats](#10-reading-stats)
11. [Discover free comics](#11-discover-free-comics)
12. [Your own comic servers](#12-your-own-comic-servers)
13. [Find it elsewhere](#13-find-it-elsewhere)
14. [Settings](#14-settings)
15. [Keyboard and mouse](#15-keyboard-and-mouse)
16. [Privacy and safety](#16-privacy-and-safety)
17. [When something goes wrong](#17-when-something-goes-wrong)

---

## 1. Getting started

**Install.** Download the `.msi` installer, or the `.zip` if you'd rather not install anything, from the [Releases page](https://github.com/ThiliX/RiftPanel/releases). The installer isn't signed yet, so Windows SmartScreen may warn you: choose **More info**, then **Run anyway**. Each release lists SHA-256 checksums, so you can check a download is genuine.

**What you need.** 64-bit Windows 10 or 11. Opening CBR and RAR comics uses the archive tool built into Windows 11.

**First start.** With an empty library, RiftPanel opens on a welcome page. Import a comic file or a folder of pictures, or find free comics to download.

![The welcome page of an empty library, with Import comic file, Import folder and Find free comics](guide/01-first-start.jpg)

RiftPanel never needs the internet to read. Everything that goes online is off until you turn it on (see [Privacy](#16-privacy-and-safety)).

## 2. Adding comics

RiftPanel opens:

- **CBZ and ZIP** files;
- **CBR and RAR** files (Windows 11);
- **folders of pictures**: JPG, PNG and WEBP pages.

There are four ways in:

- **Add comic** on Home, then **CBZ, ZIP, CBR or RAR file** or **Folder of pictures**;
- **Import** at the top of the library;
- **drag a file or folder** onto the window and drop it;
- [watch folders](#9-watch-folders), which add new comics on their own.

**Checking a new comic.** Before a comic joins your library, RiftPanel shows its pages in order so you can check them.

![The review screen: the comic's pages in a grid, the selected page large on the right, and Add to library and Add and read buttons](guide/05-add-review.jpg)

- Pages are put in reading order automatically (page 2 comes before page 10). Drag a page to move it if the order is wrong.
- **Pages that may not belong**: RiftPanel looks for adverts, previews and other extra pages, and lists any it finds so you can leave them out.
- **Comic details**: the title, series, issue, volume and description. RiftPanel fills these in from the file name and from any details stored inside the comic.
- When one file holds several books (an omnibus, or a series folder), RiftPanel notices and offers **N books found. Keep them separate**.
- **Add to library** keeps it for later. **Add and read** opens it straight away.

Your comic files are never changed, moved or deleted. RiftPanel only reads them, and remembers your page order and details in its own library.

## 3. Home

Home is the "rift gateway". The comic you're reading glows inside an energy sphere, with your next step beside it.

![Home: Lantern Coast inside the glowing sphere, Continue reading, reading stats, six tiles and a row of books](guide/02-home.jpg)

- **Continue reading** picks up exactly where you stopped. Click the sphere or the floating book, or choose **Details**, to see the comic's page.
- **Reading stats** sit under the buttons (see [Reading stats](#10-reading-stats)).
- **Tiles** take you everywhere: **All comics**, **Reading**, **Discover**, **Your servers**, **Downloads** and **Add comic**. Each tile shows a short status, such as how many comics are in progress.
- **Your books** along the bottom are what you're reading and what comes next. Use ← and → to move along them and Enter to open one.
- The settings button is at the top right.

## 4. Your library

**All comics** shows every comic as a cover.

![The library: a sidebar of sections on the left and a grid of comic covers](guide/03-library.jpg)

- **Sections** in the sidebar: Home, Discover free comics, All comics, Recently added, Recently read, Currently reading, Completed and Favorites.
- **Search** by title or series: every word you type must match.
- **Filter** by status: Any status, Not started, Reading or Completed.
- **Sort** by title, date added, last opened or progress.
- **Collections**: press **+** beside Collections to make one, then add comics to it from each comic's page. A comic can be in several collections.
- **Your servers**: press **+** to add your own Komga, Kavita or Calibre server (see [Your own comic servers](#12-your-own-comic-servers)).
- **Series**: comics in the same series are kept together, in reading order. When the comic on Home is part of a series, **All N books** shows the whole series.
- A bar under each cover shows how far you've read. A tick marks a finished comic.
- Cover size (small, medium or large) is in [Settings → Library](#14-settings).

## 5. A comic's page

Click any cover to open its page.

![A comic's page: the cover on the left; reading buttons, credits, Completed, Reading direction, Read as, Collections and more on the right](guide/04-details.jpg)

- **Start reading** or **Continue reading**, and **Read from start**.
- **♥** adds it to your favorites.
- **Click the book** to open it, or click the bookmark ribbon on it to carry on from your place. **Flip to back** turns the book over to show its back cover.
- **Credits**: writers, artists and the rest, found in the comic's own details or read from its credits page. The pencil edits them; the magnifier reads the pages again.
- **Completed** marks it finished, or not.
- **Reading direction**: Default, Left to right, or Right to left (for manga), for this comic only.
- **Read as**: Automatic, Book or Webtoon (see [Webtoon mode](#7-webtoon-mode)).
- **Collections**: tick the collections it belongs to, or make a new one.
- **Edit pages and details** reopens the page organizer (see [Editing pages and details](#8-editing-pages-and-details)).
- **Find it elsewhere** shows legal places to borrow or buy it (see [Find it elsewhere](#13-find-it-elsewhere)).
- **Look up on Metron** fills in details from the Metron comic database, if you have a Metron token.
- **Send to my server** (once you have added a server) copies the comic into the folder your server watches.
- **N books found. Separate them** appears when one file holds several books.
- **Remove** takes it out of your library. Your file stays where it is.
- **Files moved?** If you moved or renamed the comic's file or folder, use **Find folder** or **Find comic file** to link it again. Your progress, bookmarks and details are kept.

## 6. Reading

Comics open like a real book: the cover alone, then two pages side by side.

![A comic open at its cover](guide/08-reader-cover.jpg)

![Two pages open side by side, like a printed comic](guide/09-reader-spread.jpg)

**Turning pages.** Press the arrow keys, click the left or right side of the book, or drag a page corner. The page curls over like paper, with a soft page sound, and you can drag it halfway and let go to change your mind.

![A page mid-turn, curling over the one below](guide/10-page-turn.jpg)

**Two pages or one.** Choose in Quick settings or Settings → Reading. "Show the cover on its own" keeps printed pairs together the way they were printed.

**Right to left.** Manga and other right-to-left comics read from right to left. Set it for all comics in Settings → Reading, or for one comic on its page or in Quick settings.

**Quick settings.** The sliders button at the top right opens the settings you need while reading:
- pages shown (two or one);
- reading direction for this comic;
- read this comic as a book or a webtoon;
- the page-turn style and how long a turn takes;
- sound and volume.

![The reader with Quick settings open on the right](guide/11-quick-settings.jpg)

**Bookmarks.** Press **B**, or the bookmark button at the top right, to bookmark the page you're on. The list button shows every bookmark in the comic: click one to go there, use the pencil to name it, or the bin to delete it.

![The Bookmarks panel, listing one bookmark with its page picture](guide/12-bookmarks.jpg)

**Zoom.** Turn the mouse wheel, or press + and −, to zoom in around the pointer. Shift and the wheel, or ↑ and ↓, move around a zoomed page. Press 0, or click the percentage at the bottom right, to see the whole page again.

![A zoomed-in page with the zoom level shown at the bottom right](guide/13-zoom.jpg)

**Full screen and quiet reading.** F switches full screen on and off. The controls fade while you read and come back when you move the mouse. H hides them until you press it again.

**Leaving.** Esc, or the mouse's back button, closes the comic and goes back to where you were. RiftPanel saves your page as you turn, so you always carry on from the same place.

## 7. Webtoon mode

Webtoons and other phone-style comics are drawn as one long strip, to be read by scrolling. RiftPanel shows them as one long vertical page.

![A webtoon in a single tall column, scrolled to its title](guide/14-webtoon.jpg)

- **Automatic.** A comic whose pages are mostly tall strips opens as a webtoon on its own. Printed comics stay books, and one tall fold-out page doesn't make a comic a webtoon.
- **Your choice.** **Read as** on a comic's page, or in Quick settings, chooses **Automatic**, **Book** or **Webtoon** for that comic. Changing it while reading keeps your place.
- **Scrolling.** The mouse wheel scrolls, as on any long page. Space or Page Down scrolls a screen down, and Shift+Space or Page Up a screen up. ↑ and ↓ scroll a little.
- **Jumping.** ← and →, or the arrows at the bottom, jump a whole page. Home and End go to the start and the end.
- **Width.** + and −, or Ctrl and the mouse wheel, make the column wider or narrower. 0 resets it.
- **Very tall strips** are shown in pieces stacked seamlessly, so even very long strips show in full, sharp and with no gaps.
- Your place, bookmarks and reading stats follow the page you're reading as you scroll.

## 8. Editing pages and details

**Edit pages and details** on a comic's page opens the page organizer. It's the same screen as checking a new comic.

![The page organizer: page thumbnails, the chosen page large, and tools to move, rotate, leave out and use as cover](guide/06-edit-pages.jpg)

| To | Do this |
|---|---|
| Move a page | Drag it, use the arrows, Ctrl+← and Ctrl+→, or type its new number and press Enter |
| Rotate a page | The rotate button, or R |
| Leave a page out | **Leave this page out**, or Delete (the file isn't touched) |
| Choose the cover | **Use as cover**, or C |
| Use a page as the back cover | **Use as back cover** |
| Undo | Ctrl+Z |
| Start again | **Reset to automatic order** |

The **Comic details** tab edits the title, series, issue number, volume and description.

**Pages that may not belong** lists pages that look like adverts or previews. Ticked pages are left out of the book; click one to keep it.

**Credits and Metron.** RiftPanel reads credits from a comic's own details and from its credits page. With a free [Metron](https://metron.cloud) token (Settings → Internet), **Look up on Metron** finds the comic in the Metron database. It shows each detail next to yours, and you tick the ones to keep.

## 9. Watch folders

Watch folders add new comics to your library on their own. They suit a downloads folder or a folder your other devices sync into.

1. Open **Settings → Library**.
2. Under **Watch folders**, choose **Add folder** and pick a folder.
3. That's it. Comics you put in it, or in folders inside it, join your library.

![Settings, Library: where RiftPanel opens, cover size, and Watch folders with Add folder](guide/24-settings-library.jpg)

- **What counts:** CBZ, ZIP, CBR and RAR files, and folders holding two or more pictures (each issue folder becomes its own comic), up to six folders deep.
- **When it looks:**
  - a few seconds after RiftPanel starts;
  - about 20 seconds after Windows says something changed, so copying can finish;
  - every five minutes;
  - whenever you press **Check now**.
- **It waits for copying.** A file that changed in the last 15 seconds is picked up on the next check.
- **No doubles.** A comic already in your library isn't added again.
- **Removed means removed.** A comic you remove from your library isn't added back, unless its file changes.
- **Read only.** RiftPanel never changes, moves or deletes anything in a watched folder, and never follows shortcuts out of it.
- You can watch up to 20 folders. Remove one with the **×** beside it.

## 10. Reading stats

Home shows how your reading is going.

![Reading stats on Home: a bar for each of the last seven days, 4 days in a row, 129 pages this week, 2 comics finished](guide/02-home.jpg)

- **The bars** show the pages you read on each of the last seven days, with today in gold.
- **Days in a row**: your streak. It isn't broken until a whole day passes with no reading. After a streak ends, you see your best streak instead.
- **Pages this week**: over the last seven days.
- **Comics finished**, with how many this year.

Pages are counted as you turn forward through them: one page, or two for a spread. Going back to re-read, or jumping ahead with the slider, doesn't count. Days follow your computer's own date. The stats are kept only on your computer.

## 11. Discover free comics

Discover finds comics you're allowed to download and keep:
- classic public-domain comics from the **Internet Archive**;
- **Pepper&Carrot**, an openly licensed comic by David Revoy;
- **New from Marvel and DC**, listings from the Metron database if you have a Metron token.

Each comic says **why you may download it** before you do.

Discover needs the internet, so it asks first:

![Discover asking to allow the internet, with Allow the internet and Learn more](guide/16-discover-off.jpg)

Downloads go into a queue. You can pause, resume and cancel them, and they carry on after a restart. **Downloads** on Home, or the button at the top of Discover, shows them. Finished comics are added to your library and saved as CBZ files in `Documents\RiftPanel\Comics` (change this in Settings → Storage).

![The Downloads panel, empty, with the download folder and Open folder](guide/18-downloads.jpg)

## 12. Your own comic servers

RiftPanel connects to a comic server you run yourself, through its OPDS catalog:
- **Komga**;
- **Kavita**;
- **Calibre**, and other OPDS servers.

**Adding a server.** Press **+** beside **Your servers** in the library, or the **Your servers** tile on Home. Enter the catalog address your server shows you, and a user name and password if it needs them.

![Add your comic server: name, address, user name and password](guide/17-add-server.jpg)

| Server | The address to use |
|---|---|
| Komga | `http://your-pc:25600/opds/v1.2/catalog` |
| Kavita | the OPDS link in your Kavita user settings (it already holds your key) |
| Calibre | `http://your-pc:8080/opds` |

RiftPanel checks the address answers like a comic catalog before keeping it. The address, user name and password are locked to your Windows account and only ever sent to that server. Addresses starting with `http://` only work on your home network, and RiftPanel warns you when a password would travel unencrypted.

**Browsing.** Open a server to browse its sections, search it, see covers and details, and download comics into your library.

**Send to my server.** On a comic's page, **Send to my server** copies the comic into the folder your server watches, such as `\your-nas\comics`. Choose that folder the first time; your server adds the comic on its next scan, and nothing already there is replaced.

**Progress sync (Komga and Kavita).** For comics you downloaded from your Komga or Kavita server:
- The page you're on goes back to that server a few seconds after you stop turning pages, and as soon as you close the comic.
- When you open the comic's page, RiftPanel asks the server where you got to. If you read further there, in the server's own reader or another app, RiftPanel says so and carries on from that page.
- A finished comic stays finished. Going back to the start (**Read from start**) goes back on the server too.
- It's on by default once the internet is allowed. Turn it off with **Share reading progress with your Komga and Kavita servers** in Settings → Internet.
- Comics you downloaded from a server before 2.1 are linked automatically, as long as they're still in your download list.

## 13. Find it elsewhere

**Find it elsewhere** on a comic's page shows legal places to get a comic, including ones you don't have yet.

![Find it elsewhere: Borrow it free from your library, Read or buy it, In a comic shop, and Free and legal](guide/15-find-elsewhere.jpg)

- **Borrow it free from your library**: Libby (OverDrive) and hoopla, with a library card.
- **Read or buy it**: Kindle and ComiXology, and Marvel Unlimited or DC Universe Infinite when the comic is theirs.
- **In a comic shop**: the Comic Shop Locator.
- **Free and legal**: search Discover.

Links open in your web browser, and only the comic's title goes to the site you choose.

## 14. Settings

The settings button on Home, or **Settings** at the bottom of the library sidebar, opens Settings. Changes take effect straight away, and sections with a preview let you try a change before you leave. Each section can be put back to how it was.

**Reading**: two pages or one, the reading direction for all comics, and whether the cover stands on its own. The preview book on the right shows each choice.

![Settings, Reading](guide/20-settings-reading.jpg)

**Page turn**: paper curl, fold, or none. Also the turn time, how big the curl is and how deep its shadow. Drag a corner of the preview book to feel it.

![Settings, Page turn](guide/21-settings-turn.jpg)

**Sound**: all sound on or off, the volume, and each sound on its own: page turning, opening a comic, closing a comic, and bookmarks. Click a sound to hear it.

![Settings, Sound](guide/22-settings-sound.jpg)

**Look**: the moving energy background on or off, its brightness and its speed. **Reduce motion** stops the moving background, flying books and page animations.

![Settings, Look](guide/23-settings-look.jpg)

**Library**: whether RiftPanel opens on Home or All comics, the cover size, and [watch folders](#9-watch-folders).

**Internet**: the one switch that allows RiftPanel online, progress sync, the list of every place RiftPanel may contact, a connection test, and your Metron token.

![Settings, Internet](guide/25-settings-internet.jpg)

**Storage**: how much memory to keep pages ready in (more means faster turns on large comics), where downloaded comics are saved, saved previews (and clearing them), and **Check for missing files**, which finds comics whose files were moved or deleted.

![Settings, Storage](guide/26-settings-storage.jpg)

**Shortcuts**: every key, listed in the app too (see below).

![Settings, Shortcuts](guide/27-settings-keys.jpg)

**About**: the version, who made RiftPanel, and credits for its sounds and for the comics and comic details it shows.

![Settings, About](guide/28-settings-about.jpg)

## 15. Keyboard and mouse

| Key or mouse | What it does |
|---|---|
| ← → | Turn the page (in a webtoon: jump a page) |
| Click a side of the book, or drag a corner | Turn the page |
| Home / End | First or last page |
| Mouse wheel, + and − | Zoom in or out around the pointer |
| Shift + mouse wheel, ↑ ↓ | Move around a zoomed page |
| 0 | Reset zoom |
| B | Add or remove a bookmark |
| F | Full screen |
| H | Hide or show the controls |
| Esc, or the mouse's back button | Leave full screen, or close the comic |
| Space / Shift+Space | Webtoon: scroll down or up a screen |
| Page Down / Page Up | Webtoon: scroll down or up a screen |
| Ctrl + mouse wheel | Webtoon: make the column wider or narrower |
| ← → and Enter on Home | Choose a book, and open its page |
| R, C, Delete, Ctrl+← →, Ctrl+Z | Page organizer: rotate, cover, leave out, move, undo |

## 16. Privacy and safety

- **Reading never needs the internet.** Everything online is off until you allow it in Settings → Internet, and that one switch stops everything at once.
- **Only listed places.** RiftPanel can only reach the Internet Archive, Pepper&Carrot, Metron (with your token) and servers you add, and only over secure connections. Every address is checked, again after every redirect.
- **Nothing is collected.** There are no accounts, no tracking and no cookies. RiftPanel never sends your library, what you read or your name to anyone else.
  - Your own Komga or Kavita server hears which of its books you're reading and the page you're on, only when progress sync is on.
  - Metron hears only what you look up.
- **Your secrets stay locked.** Server passwords, Kavita's key and your Metron token are locked with Windows data protection, so only your Windows account on this PC can open them.
- **Comic files are treated with care.** Archives are checked for unsafe paths, hidden tricks and oversized contents before anything is read.
- **Your files are yours.** RiftPanel never changes, moves or deletes your comics.

The full list is in [PRIVACY.md](../PRIVACY.md), and how to report a security problem is in [SECURITY.md](../SECURITY.md).

## 17. When something goes wrong

- **"This page can't be shown"**: the page file is missing or damaged. RiftPanel skips it and carries on. If the whole comic moved, use **Files moved?** on its page.
- **A comic's file moved**: use **Find folder** or **Find comic file** on its page, or **Check for missing files** in Settings → Storage to find them all.
- **CBR or RAR won't open**: these need Windows 11's built-in archive tool. Converting to CBZ works everywhere.
- **Discover or a server says the internet is off**: turn it on in Settings → Internet.
- **A server won't connect**: check the address is the OPDS catalog address (see the table in [Your own comic servers](#12-your-own-comic-servers)). Check also that the user name and password are right, and that the server is running. **Test the connection** in Settings → Internet checks the listed sites.
- **Progress doesn't reach the server**: check that progress sync and the internet are both on in Settings → Internet. The note under the progress switch says what last happened. Progress sync works for comics downloaded from Komga or Kavita.
- **Windows warns before installing**: the installer isn't code-signed yet. Check the SHA-256 checksum on the release page, then choose **More info → Run anyway**.
- **Your library after an update**: RiftPanel upgrades its library automatically, and keeps a backup copy of the old one beside it (`library.v4.bak` and so on) in `%LOCALAPPDATA%\RiftPanel`.

Something not covered here? [Open an issue](https://github.com/ThiliX/RiftPanel/issues) on GitHub.
