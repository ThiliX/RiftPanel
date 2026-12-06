# Privacy

RiftPanel is a comic reader for your own PC. It has no account, no ads, no analytics and no crash reports sent anywhere. This page lists everything it can send over the internet, and what it keeps on your PC.

## Off until you turn it on

Internet features are off in a new copy of RiftPanel. Until you turn on **Settings → Internet**, RiftPanel makes no connections at all. Turning it off again stops requests that are running.

## Who RiftPanel talks to, and what they receive

RiftPanel can only reach the places below. Every address is checked against this list, and again after each redirect.

| Place | When | What it receives |
|---|---|---|
| Internet Archive (`archive.org`) | Discover lists classic comics, you search Discover, or you download a classic | The words you search for, and which comic you look at or download |
| Pepper&Carrot (`peppercarrot.com`) | Discover lists or downloads Pepper&Carrot | Which episode and language you download |
| Metron (`metron.cloud`, `static.metron.cloud`) | Only when you have added your own Metron token: Look up on Metron, and New from Marvel and DC | Your token (Metron uses it to know the request is yours), the titles and issues you look up, and which covers are shown |
| Your own comic servers | Only servers you add | Your server address, user name and password go only to that server |
| Progress sync (Komga, Kavita) | Only the server a comic came from, when sharing progress is on | Which of its books you are reading and the page you are on |

All of them see your internet address, as any website does, and that RiftPanel made the request (it says `RiftPanel/2.1.0`, with nothing about you). Connections use Windows' own secure connection, and a bad certificate always stops one. RiftPanel keeps no cookies and no web cache.

## Find it elsewhere

The links on a comic's page (Libby, hoopla, Kindle, Marvel Unlimited, DC Universe Infinite, Comic Shop Locator) open in your own browser, and only when you click one. RiftPanel sends nothing itself. The site you open sees the comic's title as its search.

## What stays on your PC

Everything below is kept in `%LOCALAPPDATA%\RiftPanel`, unless noted. Nothing in it is sent anywhere.

| What | Notes |
|---|---|
| Your library, reading progress, bookmarks and settings | `library.db` and a few small files |
| Server links | `library.db`: for comics downloaded from your own Komga or Kavita server, which book they are there (never the key or password) |
| Reading stats | `library.db`: how many pages you read on each day, for the streak and stats on Home. Never sent anywhere |
| Watch folders | `watch.json`: the folders you chose, and which comics in them RiftPanel has already dealt with. Those folders are only ever read |
| Your Metron token and server passwords | `keys.json`, locked with Windows data protection: only your Windows account on this PC can open them |
| Covers and previews | Made from your own comics, to show them faster |
| Discover lists, Metron answers and downloads in progress | Saved for a while so pages open faster and downloads can continue |
| `crash.txt` and `riftpanel.log` | Only if something goes wrong; they stay on your PC unless you share them |
| Unpacked CBR and RAR comics | In your Temp folder (`%TEMP%\RiftPanel\rar`); only the last four are kept |

Downloaded comics are saved to `Documents\RiftPanel\Comics`, or the folder you choose.

## Your comic files

RiftPanel never changes, moves or uploads your comic files. **Send to my server** only copies a comic into a folder you choose.

## Removing everything

Uninstalling keeps your library in case you reinstall. To remove it too, delete `%LOCALAPPDATA%\RiftPanel` and `%TEMP%\RiftPanel`.
