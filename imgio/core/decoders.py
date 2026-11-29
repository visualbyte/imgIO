"""Decoder plug-ins (PRD F27).

Pillow handles PNG, JPEG, WebP, GIF, BMP and TIFF out of the box. HEIC and AVIF
come from pillow-heif, which teaches Pillow to open them. Camera RAW comes from
one of two backends: macOS ImageIO in `raw_macos`, which matches what Preview
shows, or rawpy in `raw_libraw` where ImageIO does not exist. Both return an
ordinary Pillow image, so nothing outside this file and `convert` knows which
one ran.
"""

from __future__ import annotations

from PIL import Image

from . import raw_libraw, raw_macos

# A 100 MP photo is a normal file for this app, and Pillow's default ceiling is
# about 89 MP. Raise it, and treat anything past 300 MP as a bomb rather than
# spending minutes decoding it.
Image.MAX_IMAGE_PIXELS = 300_000_000

#: Camera files, resolved by a RAW backend rather than by Pillow. ImageIO and
#: LibRaw both pick the decoder by content, so this list only decides which
#: paths are offered to the user.
RAW_SUFFIXES = frozenset(
    {
        ".cr2",  # Canon
        ".cr3",  # Canon
        ".crw",  # Canon, older PowerShot
        ".nef",  # Nikon
        ".nrw",  # Nikon, Coolpix
        ".arw",  # Sony
        ".sr2",  # Sony
        ".srf",  # Sony
        ".raf",  # Fujifilm
        ".orf",  # Olympus, OM System
        ".rw2",  # Panasonic
        ".pef",  # Pentax
        ".srw",  # Samsung
        ".dng",  # Adobe, Leica, Ricoh, phones
        ".3fr",  # Hasselblad
        ".fff",  # Hasselblad
        ".iiq",  # Phase One
        ".rwl",  # Leica
        ".x3f",  # Sigma
        ".mrw",  # Minolta
        ".erf",  # Epson
        ".kdc",  # Kodak
        ".dcr",  # Kodak
    }
)

#: File extensions offered to the user as "supported".
SUPPORTED_SUFFIXES = frozenset(
    {".png", ".jpg", ".jpeg", ".jpe", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".avif"}
) | RAW_SUFFIXES

#: Tried in this order. ImageIO first: it ships with macOS and needs nothing
#: extra, and its rendering is the one the system's own viewer shows.
RAW_BACKENDS = (raw_macos, raw_libraw)



_heif_error: str | None = None


def register() -> None:
    """Make every optional format available to Pillow. Safe to call twice."""
    global _heif_error
    try:
        import pillow_heif
    except ImportError:
        _heif_error = "HEIC support is not installed"
        return

    pillow_heif.register_heif_opener()
    # AVIF is decoded by the same library and is useful for free.
    try:
        pillow_heif.register_avif_opener()
    except AttributeError:
        pass


def heif_unavailable_reason() -> str | None:
    """None if HEIC decoding works, otherwise a sentence for the user."""
    return _heif_error


def is_supported(path) -> bool:
    """Cheap check by extension. The real test is whether Pillow can open it."""
    return path.suffix.lower() in SUPPORTED_SUFFIXES


def is_raw(path) -> bool:
    """True for camera files that need a RAW decoder rather than Pillow."""
    return path.suffix.lower() in RAW_SUFFIXES


def _raw_backend():
    """The first backend that works on this machine, or None."""
    for backend in RAW_BACKENDS:
        if backend.unavailable_reason() is None:
            return backend
    return None


def raw_unavailable_reason() -> str | None:
    """None if camera RAW decoding works here, otherwise a sentence for the user."""
    if _raw_backend() is not None:
        return None
    # Prefer "this build is missing a dependency" over "this platform has no
    # such pipeline": the first one is something the user can act on.
    reasons = [backend.unavailable_reason() or "" for backend in RAW_BACKENDS]
    missing = [reason for reason in reasons if "not installed" in reason]
    return missing[0] if missing else "Camera RAW is not supported on this system"


def decode_raw(path) -> Image.Image:
    """Develop one camera file into a Pillow image (ICC profile and EXIF included)."""
    backend = _raw_backend()
    if backend is None:
        raise Image.UnidentifiedImageError(raw_unavailable_reason() or "")
    return backend.decode(path)

