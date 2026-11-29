# Third-party notices

imgIO is released under the MIT licence. It uses the work below, and the
notices are reproduced as those licences require.

## Lucide icons

The pictograms in `imgio/ui/icons.py` come from **Lucide** (lucide-static 1.73.0),
https://lucide.dev, including the settings, clock, file-check, triangle-alert and
file-x symbols.

ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

## Qt for Python (PySide6)

Distributed under the GNU Lesser General Public License, version 3. The app
links to it without modification; Qt's source is available from
https://www.qt.io and https://code.qt.io. The licence text and the offer of
source are to be shipped with the packaged builds at release.

## Pillow

Distributed under the MIT-CMU licence (also known as the Historical Permission
Notice and Disclaimer). Copyright (c) 2010 by Jeffrey A. Clark and contributors.

## pillow-heif and libheif

pillow-heif is distributed under the BSD 3-Clause licence. libheif, bundled
inside that wheel, is distributed under the GNU Lesser General Public License,
version 3.

## PyObjC

Camera RAW decoding on macOS uses **PyObjC** (`pyobjc-framework-Quartz`) to call
ImageIO, the system's own image pipeline. PyObjC is distributed under the MIT
licence. Copyright (c) 2002-2026 Ronald Oussoren and contributors.

## rawpy and LibRaw

Camera RAW decoding on Windows uses **rawpy**, distributed under the MIT
licence. rawpy bundles **LibRaw** for demosaicing and colour rendering, which is
distributed under the GNU Lesser General Public License, version 2.1, and the
Common Development and Distribution License, version 1.0.

---

The full licence texts of Qt, Pillow, pillow-heif, libheif, PyObjC, rawpy and
LibRaw are added to the packaged app at release (milestone 6 in the PRD). This
file records what is in use now.
