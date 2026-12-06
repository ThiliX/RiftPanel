# Changelog

## Unreleased

- A full user guide with pictures: docs/user-guide.md
- In a webtoon, the reader's controls sit on a dark band so they never cover the art; the Shortcuts list includes the webtoon keys and the mouse's back button
- About: the credit for Discover's comics and Metron's details had the wrong heading
- Progress sync: comics you downloaded from your own Komga or Kavita server send the page you're on back to that server, and when you have read further there (in its own reader or another app), RiftPanel carries on from that page. On by default once the internet is allowed; switch it off in Settings, Internet. Only your own server hears it, and Kavita's key is never stored with the comic
- Webtoon mode: comics drawn as tall strips open as one long vertical scroll. The wheel, Space, Page Up and Page Down scroll; the arrow keys jump a page; Ctrl and the wheel, or + and -, widen the column. Very tall strips are shown in slices, so nothing is cut off. "Read as" on a comic's page (or in the reader's quick settings) chooses Book or Webtoon for any comic
- Reading stats on Home: your reading streak, pages read this week with a bar for each day, and how many comics you have finished. Counted from the pages you turn (skipping ahead doesn't count), and kept only on your computer
- Watch folders: choose folders in Settings, Library, and new comics you put in them (or in folders inside them) join your library on their own. Files still being copied are waited for, and a comic you remove isn't added again
- Every pull request now runs the full test suite on Windows, and GitHub checks for known vulnerabilities in the locked libraries (pip-audit), risky code (CodeQL) and committed secrets (gitleaks) on every change and weekly; Dependabot proposes updates
- Security: a Kavita server's address (which carries its key) is no longer saved in plain text with a download; older downloads are locked when RiftPanel starts
- Security: a warning when a server password would travel unencrypted over http://
- Security: downloads only decode the picture formats scans use, and file names never take a Windows device name such as CON
- Release builds use exact, checked library versions (packaging/constraints.txt); SECURITY.md says how to report a problem

## 2.0.0

- The bookmark sound is now a real page flick, from the same recording as the opening sound
- Find it elsewhere: on a comic's page, legal places to get it. Borrow it free from your library (Libby, hoopla), read or buy it (Kindle and ComiXology, and Marvel's or DC's own service when the comic is theirs), find a comic shop, or search Discover. Links open in your browser
- CBR and RAR comics open, using the archive tool built into Windows 11
- The mouse wheel zooms the page around the pointer; Shift and the wheel moves around a zoomed page
- The mouse's back button goes back, like Esc
- Opening or closing a comic sends the background's tendrils sweeping towards it, instead of a ring of light
- A new home: the rift gateway. The book you're reading glows inside an energy sphere, with wisps of light streaming out of it and a gentle breathing glow; the background's tendrils all run into it, and clicking it sends out a pulse of light before the cover flies to its page. There is a labelled tile for every part of RiftPanel (All comics, Reading, Discover, Your servers, Downloads and Add comic) and your books below
- New settings screen: sections with a live preview of a book you can turn, sounds you can play, and your covers
- About shows who made RiftPanel and its sounds
- Quick settings while reading, a reset for each section, and a choice to start on Home or All comics
- Fixed: turning Reduce motion off made the background's energy disappear until the next start
- Internet settings: off until you turn it on, with the list of places RiftPanel may contact (groundwork for finding comics)
- Discover: find free comics (Pepper&Carrot and hand-checked public domain classics), see why each may be shared, and download one into your library
- Look up on Metron: with your own free token, fill in a comic's series, issue, description and credits, choosing what to keep
- Downloads: a queue with pause, resume and cancel that carries on after a restart; finished comics go straight into your library, and you can choose the folder
- New from Marvel and DC in Discover, through your Metron token, with where to read each one; Discover covers load several at a time
- Your own comic servers: add Komga, Kavita, Calibre or any OPDS catalog, browse and search it, and download books into your library
- Send to my server: copy a comic into the folder your Komga, Kavita or Calibre server watches
- Wider Discover search: typing also searches library and museum scans on the Internet Archive. A result is only shown when a library scanned it, every date on it is old enough to be public domain, and the Internet Archive doesn't restrict it; it's checked again before downloading
- Fixed: choosing a folder on a sleeping or disconnected network drive could freeze the window
- If the window ever stops responding, RiftPanel writes where it was stuck to crash.txt

## 1.3.0

- A home page: the book you are reading on a big screen, your other books in a row below, and a way to all comics
- A file or folder that holds several books is separated into them, each with its own progress; All comics shows the series once, under its first cover
- Extra pages are looked for automatically, also by comparing the pictures themselves, and a comic's page offers them for review
- The back of a book is a real back cover, one you choose (Use as back cover), or one made from the front; never just the last image
- Find ads, scanner logos and repeated pages, review them, and leave them out of the book (Edit pages and details)
- Credits: RiftPanel reads who made a comic from its ComicInfo.xml or its pages (on this PC, with Windows' own text reader), and you can correct them
- Books open on the page you left and close again with their real pages
- A bookmark ribbon on a started comic takes you back to your place; looking around from the cover no longer moves it
- The book glides smoothly to the side when you turn to or from a cover
- A comic's page shows a larger cover you can flip to see the back; click it to open at the cover
- Books fly off the shelf, zoom in and swing open when you start reading, then fly back
- A soft bloom and pulse when a comic opens or closes, instead of light rays
- The background no longer follows the mouse

## 1.2.0

- Recorded sounds for opening and closing a comic
- New look: purple-blue reality tendrils over a slow galaxy, new colors, and glowing buttons and progress bars

## 1.1.1 (unreleased)

- RiftPanel is now under GPL-3.0, with license notices for bundled software and the page-turn sound
- OpenSSL, which RiftPanel never used, is no longer included

## 1.1.0 (unreleased)

- New look: original reality-energy background with woven strands, particles and ripples
- Settings for energy brightness, speed, mouse movement, and turning the background off
- New centered welcome screen, screen fades, and softer dialog opening
- Energy light around hovered and selected covers

## 1.0.1 (unreleased)

- Installer screens for start, progress, finished, already installed, stopped and failed

## 1.0.0 (unreleased)

- Windows installer and portable ZIP
- Recorded page-turn sounds that vary from turn to turn
- Settings for cover size, reduced motion, page memory, saved previews and missing files
- Better screen reader descriptions
- The window fits small screens
- Unexpected errors are logged, and a failed start shows a message

## 0.3.0 (unreleased)

- Zoom and pan
- Bookmarks with notes, a bookmark ribbon on the page, and a bookmark sound
- Reading direction for each comic
- Page turning without animation
- Home and End keys

## 0.2.0 (unreleased)

- Saved library: bookshelf, comic details, search, status filter, sorting, favorites and collections
- Page order, removed pages, rotations, cover and details are saved and can be edited later
- Reading position and completion are saved
- Importing the same comic twice opens the saved one
- Moved comics can be found again
- Settings moved from JSON into the library database (old settings are carried over)

## 0.1.0 (unreleased)

- App shell, original logo, artwork, icons and sounds
- Opening folders, CBZ and ZIP files with safety checks and natural page order
- Reader with draggable page curl, fold fallback, one/two-page modes and right to left
- Page organizer with drag and drop, rotation, cover choice, undo and comic details
- Settings saved between runs
- Automated tests for the core and the interface
