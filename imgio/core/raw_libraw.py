"""Camera RAW decoding through rawpy (LibRaw), for Windows.

macOS develops camera files with its own pipeline (`raw_macos`), which needs no
extra library. Windows has no equivalent, so it uses rawpy: a wheel around
LibRaw, MIT licensed, with wheels for `win_amd64` and `win_arm64` on every
Python the app supports.

LibRaw renders the sensor data itself - demosaic, camera white balance, tone
curve - and returns sRGB, so the colour profile attached here is sRGB rather
than the camera's own. It also turns the picture upright on its way out, so the
orientation tag is set to 1; writing the file's own orientation would rotate the
result a second time.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

from PIL import Image, ImageCms, UnidentifiedImageError

log = logging.getLogger(__name__)

_unavailable: str | None = None
_checked = False
_srgb: bytes | None = None


def _rawpy():
    """The rawpy module, or None when it is not installed here."""
    global _unavailable, _checked
    if not _checked:
        _checked = True
        try:
            import rawpy
        except ImportError:
            _unavailable = "Camera RAW support (rawpy) is not installed"
    if _unavailable is not None:
        return None
    import rawpy

    return rawpy


def unavailable_reason() -> str | None:
    """None if this backend can develop camera files, otherwise one sentence."""
    _rawpy()
    return _unavailable


def decode(path: Path) -> Image.Image:
    """Develop one camera file into an RGB Pillow image at full resolution."""
    rawpy = _rawpy()
    if rawpy is None:
        raise UnidentifiedImageError(_unavailable or "")
    path = Path(path)

    try:
        with rawpy.imread(str(path)) as raw:
            pixels = raw.postprocess(use_camera_wb=True, output_bps=8)
            exif_source, other, lens = _metadata(rawpy, raw)
    except rawpy.LibRawError as exc:
        raise UnidentifiedImageError(f"{path.name} is not a camera file LibRaw can read") from exc

    image = Image.fromarray(pixels)
    if image.mode != "RGB":
        image = image.convert("RGB")
    profile = _srgb_profile()
    if profile:
        image.info["icc_profile"] = profile
    try:
        exif = _exif(exif_source, other, lens, image.size)
    except Exception:
        # A camera that reports a tag in a shape Pillow cannot write costs the
        # metadata, never the conversion.
        log.exception("Could not carry EXIF from %s", path)
        exif = None
    if exif:
        image.info["exif"] = exif
    return image


def _metadata(rawpy, raw):
    """The EXIF Pillow can read from the embedded preview, plus rawpy's own fields."""
    preview = None
    try:
        thumb = raw.extract_thumb()
        if thumb.format == rawpy.ThumbFormat.JPEG:
            with Image.open(io.BytesIO(thumb.data)) as opened:
                preview = opened.getexif()
    except Exception:  # noqa: BLE001 - any failure here only costs the preview tags
        # Many files have no preview at all; the rawpy fields still work.
        preview = None
    return preview, raw.other, raw.lens


def _exif(preview, other, lens, size) -> bytes | None:
    """Rebuild the tags a viewer or a print shop expects."""
    exif = Image.Exif()
    if preview is not None:
        for tag in (0x010F, 0x0110, 0x0132, 0x013B, 0x829A, 0x829D, 0x8827, 0x9003, 0x920A):
            value = preview.get(tag)
            if value not in (None, ""):
                exif[tag] = value
        for tag, value in preview.get_ifd(0x8769).items():
            if value not in (None, ""):
                exif.get_ifd(0x8769)[tag] = value

    exif[0x0131] = "imgIO"
    # libraw has already turned the picture upright, so the tag must say so.
    exif[0x0112] = 1

    exif_ifd = exif.get_ifd(0x8769)
    exif_ifd[0x829A] = _rational(getattr(other, "shutter_speed", None)) or exif_ifd.get(0x829A)
    exif_ifd[0x829D] = _rational(getattr(other, "aperture", None)) or exif_ifd.get(0x829D)
    exif_ifd[0x920A] = _rational(getattr(other, "focal_length", None)) or exif_ifd.get(0x920A)
    if getattr(other, "iso_speed", None):
        exif_ifd[0x8827] = int(other.iso_speed)
    taken = _timestamp(other)
    if taken:
        exif_ifd[0x9003] = taken
    model = str(getattr(lens, "model", "") or "").strip()
    if model:
        exif_ifd[0xA434] = model
    make = str(getattr(lens, "make", "") or "").strip()
    if make:
        exif_ifd[0xA433] = make
    exif_ifd[0xA002] = size[0]
    exif_ifd[0xA003] = size[1]

    for tag, value in list(exif_ifd.items()):
        if value in (None, ""):
            del exif_ifd[tag]
    return exif.tobytes()


def _timestamp(other) -> str | None:
    """rawpy reports a datetime; EXIF wants 'YYYY:MM:DD HH:MM:SS'."""
    taken = getattr(other, "timestamp", None)
    if taken is None or getattr(taken, "year", 0) < 1990:
        return None
    return taken.strftime("%Y:%m:%d %H:%M:%S")


def _rational(value, limit: int = 10_000):
    """EXIF wants shutter, aperture and focal length as fractions."""
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return None
    for denominator in (1, 10, 100, 1000, limit):
        numerator = round(value * denominator)
        if abs(numerator / denominator - value) < 1e-9:
            break
    else:
        numerator, denominator = round(value * limit), limit
    divisor = _gcd(abs(numerator), denominator)
    return (numerator // divisor, denominator // divisor)


def _gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a or 1


def _srgb_profile() -> bytes | None:
    """A small sRGB profile, made once by littleCMS (shipped inside Pillow)."""
    global _srgb
    if _srgb is None:
        try:
            _srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        except Exception:
            log.exception("Could not build an sRGB profile")
            return None
    return _srgb
