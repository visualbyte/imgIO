"""Camera RAW decoding through macOS ImageIO (PRD F29).

ImageIO is the system's own RAW pipeline. It ships with macOS, needs nothing to
be compiled, and develops most consumer and professional formats at full sensor
resolution with Apple's colour rendering: Canon (CR2, CR3, CRW), Nikon (NEF,
NRW), Sony (ARW, SR2), Fujifilm (RAF), Olympus/OM System (ORF), Panasonic
(RW2), Pentax (PEF), Adobe (DNG), Hasselblad (3FR, FFF), Phase One (IIQ),
Leica (RWL), Sigma (X3F) and the rest of Apple's list.

The PRD named rawpy (LibRaw) as the likely route for every platform. On macOS
it was measured and dropped: rawpy 0.28.0 publishes no Intel-Mac wheel at all
(only `macosx_11_0_arm64`), so the `macos-intel` build in
`.github/workflows/build.yml` could never install or package it. ImageIO covers
the same cameras with no dependency of its own. Windows has no such pipeline, so
it uses rawpy (`raw_libraw`).

Decoding happens off the main thread, like every other input, and returns an
ordinary Pillow image so nothing downstream needs to know where it came from.
"""

from __future__ import annotations

import logging
import math
import sys
from pathlib import Path

from PIL import Image, UnidentifiedImageError

log = logging.getLogger(__name__)

_unavailable: str | None = None
_checked = False


def _frameworks():
    """Quartz and NSURL, or None when this is not a Mac or pyobjc is missing."""
    global _unavailable, _checked
    if not _checked:
        _checked = True
        if sys.platform != "darwin":
            _unavailable = "Camera RAW needs macOS ImageIO"
        else:
            try:
                import Quartz
                from Foundation import NSURL

                del Quartz, NSURL  # imported to prove they are there
            except ImportError:
                _unavailable = "Camera RAW support (macOS ImageIO) is not installed"
    if _unavailable is not None:
        return None
    import Quartz
    from Foundation import NSURL

    return Quartz, NSURL


def unavailable_reason() -> str | None:
    """None if RAW decoding works here, otherwise one sentence for the user."""
    _frameworks()
    return _unavailable


def decode(path: Path) -> Image.Image:
    """Develop one camera file into an RGB Pillow image at full resolution.

    The pixels are returned as stored, with the file's own profile attached as
    `icc_profile` and its EXIF rebuilt into `exif`, so the rest of the pipeline
    (rotation, flattening, metadata) behaves exactly as it does for a JPEG.
    """
    frameworks = _frameworks()
    if frameworks is None:
        raise UnidentifiedImageError(_unavailable or "")
    Quartz, NSURL = frameworks

    source = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(str(path)), None)
    if source is None:
        raise UnidentifiedImageError(f"{path.name} is not an image the system can read")

    properties = Quartz.CGImageSourceCopyPropertiesAtIndex(source, 0, None) or {}
    width = int(properties.get("PixelWidth") or 0)
    height = int(properties.get("PixelHeight") or 0)
    if width and height and width * height > Image.MAX_IMAGE_PIXELS:
        raise Image.DecompressionBombError(f"{path.name} is larger than this app will decode")

    cgimage = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
    if cgimage is None:
        raise UnidentifiedImageError(f"{path.name} could not be developed")

    image, profile = _to_pillow(Quartz, cgimage, properties)
    if profile:
        image.info["icc_profile"] = profile
    try:
        exif = _exif(properties, image.size)
    except Exception:
        # A camera that reports a tag in a shape Pillow cannot write costs the
        # metadata, never the conversion.
        log.exception("Could not carry EXIF from %s", path)
        exif = None
    if exif:
        image.info["exif"] = exif
    return image


def _to_pillow(Quartz, cgimage, properties):
    """Draw the developed image into an 8-bit RGB buffer and wrap it for Pillow."""
    width = Quartz.CGImageGetWidth(cgimage)
    height = Quartz.CGImageGetHeight(cgimage)
    space = Quartz.CGImageGetColorSpace(cgimage) or Quartz.CGColorSpaceCreateDeviceRGB()
    flags = Quartz.kCGImageAlphaNoneSkipLast | Quartz.kCGBitmapByteOrderDefault

    context = Quartz.CGBitmapContextCreate(None, width, height, 8, 0, space, flags)
    if context is None:
        # A profile the system will not draw into (rare): fall back to plain RGB.
        space = Quartz.CGColorSpaceCreateDeviceRGB()
        context = Quartz.CGBitmapContextCreate(None, width, height, 8, 0, space, flags)
    if context is None:
        raise UnidentifiedImageError("Not enough memory to develop this file")

    Quartz.CGContextSetInterpolationQuality(context, Quartz.kCGInterpolationHigh)
    Quartz.CGContextDrawImage(context, Quartz.CGRectMake(0, 0, width, height), cgimage)
    rendered = Quartz.CGBitmapContextCreateImage(context)
    if rendered is None:
        raise UnidentifiedImageError("Not enough memory to develop this file")

    data = Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(rendered))
    image = Image.frombytes("RGB", (width, height), bytes(data), "raw", "RGBX")

    profile = Quartz.CGColorSpaceCopyICCData(space)
    return image, (bytes(profile) if profile else None)


def _dictionary(properties, name):
    """ImageIO spells its dictionaries as 'Exif' or, for RAW, '{Exif}'."""
    return properties.get(name) or properties.get("{" + name + "}") or {}


def _exif(properties, size) -> bytes | None:
    """Rebuild the tags a viewer or a print shop expects, from the file's own."""
    tiff = _dictionary(properties, "TIFF")
    source = _dictionary(properties, "Exif")
    aux = _dictionary(properties, "ExifAux")

    exif = Image.Exif()
    orientation = int(properties.get("Orientation") or 1)
    exif[0x0112] = orientation
    exif[0x0131] = "imgIO"
    for tag, value in (
        (0x010F, tiff.get("Make")),
        (0x0110, tiff.get("Model")),
        (0x0132, tiff.get("DateTime")),
        (0x013B, tiff.get("Artist")),
    ):
        text = str(value or "").strip()
        if text:
            exif[tag] = text

    exif_ifd = exif.get_ifd(0x8769)
    for tag, value in (
        (0x9003, source.get("DateTimeOriginal")),
        (0x9004, source.get("DateTimeDigitized")),
        (0x829A, _rational(source.get("ExposureTime"))),
        (0x829D, _rational(source.get("FNumber"))),
        (0x920A, _rational(source.get("FocalLength"))),
        (0x9204, _rational(source.get("ExposureBiasValue"))),
        (0x8827, _first(source.get("ISOSpeedRatings"))),
        (0x8833, _first(source.get("ISOSpeed"))),
        (0xA405, _first(source.get("FocalLenIn35mmFilm"))),
        (0xA433, source.get("LensMake")),
        (0xA434, source.get("LensModel") or aux.get("LensModel")),
    ):
        if value not in (None, ""):
            exif_ifd[tag] = value
    exif_ifd[0xA002] = size[0]
    exif_ifd[0xA003] = size[1]

    return exif.tobytes()


def _first(value):
    """ImageIO reports some single numbers as a one-item list."""
    if isinstance(value, (tuple, list)):
        return value[0] if value else None
    return value


def _rational(value):
    """EXIF wants exposure and aperture as a fraction, not a float."""
    value = _first(value)
    if not isinstance(value, float):
        return value
    if value == 0:
        return None
    for denominator in (1, 10, 100, 1000, 10000):
        numerator = round(value * denominator)
        if abs(numerator / denominator - value) < 1e-9:
            break
    else:
        numerator, denominator = round(value * 10000), 10000
    divisor = math.gcd(abs(numerator), denominator)
    return (numerator // divisor, denominator // divisor)
