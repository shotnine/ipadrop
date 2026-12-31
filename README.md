# IPA Drop

Opens IPA files on iPhone and hands them to [BariStore](https://github.com/barismd/BariStore), the app store that runs in a-Shell mini. iOS 17 or later. Unofficial: not made by or connected to BariStore.

**Install:** add the source `https://raw.githubusercontent.com/shotnine/altstore/main/source.json` (all my apps) or `https://raw.githubusercontent.com/shotnine/ipadrop/main/altstore/source.json` (only this one) to AltStore, SideStore or BariStore, or download the IPA from [Releases](https://github.com/shotnine/ipadrop/releases).

## What it does

- **Share an IPA to it** from any app, or tap one in Files. BariStore opens with that app and asks before it installs.
- **Zip, 7z and rar:** takes the IPA out of the archive and sends only that. If there are several, you choose one. For protected archives it asks for the password and doesn't save it.

## Set up once

IPA Drop needs a small add-on, because BariStore's links only take web addresses.

1. Install BariStore in **a-Shell mini** (not a-Shell).
2. Save [`a-shell/baristore-files.py`](a-shell/baristore-files.py) to On My iPhone › a-Shell mini, quit BariStore, and run this in a-Shell mini:
   ```
   python3 ~/Documents/baristore-files.py
   ```
   It creates the folder BariStore Inbox and adds one line to BariStore's start command. BariStore's own files aren't changed. `python3 ~/Documents/baristore-files.py remove` takes it out again.
3. Start BariStore. In IPA Drop, tap **Choose folder…** and choose On My iPhone › a-Shell mini › BariStore Inbox.

To open IPAs with IPA Drop by default, touch and hold one in Files, tap **Get Info** and choose IPA Drop there.

The add-on also changes BariStore a little:

- **Open most recent IPA** on the Add IPA page opens the newest IPA in BariStore Inbox.
- **Open app** on the message after an install opens the app.
- **The inbox empties itself.** Once an IPA from BariStore Inbox is installed, every IPA that was in that folder when you opened it is deleted, also ones you didn't install. If the install fails, they stay. Don't keep IPAs there that you want to save.

Tested with BariStore 1.7.6; an update of BariStore can break it. To update the add-on, save the new file over the old one and do step 2 again.

## Building

Made on Linux with [xtool](https://github.com/xtool-org/xtool). The archive engine comes from [Tandem](https://github.com/shotnine/tandem), which has to be in a folder next to this one:

```
git clone https://github.com/shotnine/tandem
git clone https://github.com/shotnine/ipadrop
cd ipadrop && ./build.sh --same
```

`./check.sh some.ipa` tests finding and unpacking IPAs on Linux.

MIT licensed. The app includes 7-Zip's engine, © Igor Pavlov, GNU LGPL 2.1 or later, with some parts under BSD licences. Its RAR code carries the unRAR restriction: it may not be used to develop a RAR (WinRAR) compatible archiver. The texts and the source are in [Tandem's `Sources/C7z`](https://github.com/shotnine/tandem/tree/main/Sources/C7z).
