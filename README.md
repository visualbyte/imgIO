# imgIO

Drag image files onto a small window and JPG or PNG copies appear in a `converted_imgIO` folder beside the originals. No dialogs, no uploads, no accounts.

This is the **proof of concept** described in the PRD (`documents/PRD Drag-and-Drop Image Converter (macOS + Windows).md`). It proves the whole path works: read a file, convert it, name it without overwriting anything, and write it into a folder of its own.

## What the proof of concept does

- Accepts dropped files and folders, plus **File → Open…** (Cmd+O).
- Reads PNG, JPEG, WebP, GIF (first frame), BMP, TIFF, HEIC/AVIF, and camera RAW (CR2, CR3, NEF, ARW, DNG, RAF, ORF, RW2 and more) at full resolution.
- Writes one output per input into `converted_imgIO` beside the source, never overwriting anything. Settings can send them beside the original instead, or into one folder you choose.
- Applies EXIF rotation, flattens transparency onto white for JPG, and keeps the colour profile and EXIF data.
- Converts off the main thread, one file at a time, with progress.
- Shrinks to a long edge (1080 to 3840 px, or any number) or to fit inside a width × height box, never enlarging and never cropping (F34).
- Remembers format, JPG quality, destination and size between launches.
- Announces a clean result with a green tick, then clears itself after three seconds. Anything skipped or failed stays on screen until the next drop.
- Reports per-file details with before/after sizes.

## What is not built yet

Settings live in a window of their own, but the update feature (F25, F26) and the P1 items (app-icon drop, recursive folders) are still to come. See section 10 of the PRD for the milestones.

Camera RAW is read on macOS through the system's own pipeline, and on Windows through LibRaw. The Windows build has not been produced or run on Windows hardware yet.

## Install

Releases are built by `.github/workflows/release.yml` on a `v*` tag and published as a draft on the Releases page.

- **macOS** — open the `.dmg` and drag `imgIO` onto the `Applications` folder beside it. The disk image is signed with a Developer ID, notarized by Apple and stapled, so Gatekeeper opens it without a warning on a machine that has never seen the download.
- **Windows** — run the `setup.exe`. It installs for the current user only, so it never asks for an administrator password, and it can be uninstalled from Settings → Apps. The installer is unsigned: on first run SmartScreen shows *Windows protected your PC*. Choose **More info**, then **Run anyway**.

The release job needs six repository secrets. Without them the macOS job stops at signing instead of uploading something unsigned: `MACOS_CERT_P12` and `MACOS_CERT_PASSWORD` (a Developer ID Application certificate exported as `.p12`), `KEYCHAIN_PASSWORD` (any random string), and `NOTARY_APPLE_ID`, `NOTARY_TEAM_ID` and `NOTARY_APPLE_PASSWORD` (an Apple ID app-specific password).

To produce the macOS disk image by hand — for example to check signing before tagging — build with PyInstaller as CI does, then:

```shell
NOTARY_APPLE_ID=you@example.com NOTARY_TEAM_ID=TEAMID NOTARY_APPLE_PASSWORD=xxxx-xxxx-xxxx-xxxx \
  packaging/macos/sign_and_package.sh dist/imgIO.app 0.1.0
```

`brew install create-dmg` gives the styled window; without it the script still builds a disk image, just without the drawn background.

## Requirements

- macOS 14 or later, or Windows 10 or later (only macOS is tested so far)
- Python 3.11 or later

## Run it from source

```shell
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python main.py
```

On Windows the paths are `.venv\Scripts\pip` and `.venv\Scripts\python`.

## Tests

```shell
.venv/bin/python -m pytest
.venv/bin/ruff check imgio tests main.py
```

The tests cover naming and collisions (including case and Unicode differences), output destination, format conversion, transparency, EXIF rotation, odd colour modes, animated files, unreadable files, HEIC, and camera RAW. A real camera file is only decoded when one is named in `IMGIO_RAW_FIXTURE`.

## Notes for developers

- `imgio/core/` has no Qt imports, so it can be tested and reused on its own.
- Camera RAW has two backends behind one call. macOS uses ImageIO (`imgio/core/raw_macos.py`), because rawpy publishes no Intel-Mac wheel and the `macos-intel` build could not install it. Windows uses rawpy/LibRaw (`imgio/core/raw_libraw.py`), which has wheels for both Windows architectures. Both return an ordinary Pillow image, so rotation, flattening and saving run through the same code as every other input.
- The output name is reserved by creating the file exclusively, then the image is written to a temporary file beside it and renamed into place. A crash or a full disk cannot leave a half-written image or overwrite an existing one.
- Only `PySide6-Essentials` is installed. The full `PySide6` package also pulls in Qt WebEngine, about 250 MB of code this app never uses.
- The pictograms are Lucide (ISC licence), painted from their SVG at any size and colour. See `THIRD_PARTY_NOTICES.md`.
