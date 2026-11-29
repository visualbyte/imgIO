"""Camera RAW input (PRD F29).

The decoder lives behind the plug-in interface from F27, so these tests cover
three things: the extensions offered to the user, the failure the app reports
where the platform cannot develop a camera file, and the decode-to-save path
itself. A real camera file is only decoded when one is named in
IMGIO_RAW_FIXTURE, because a single RAW is 15 to 50 MB and no test fixture in
this repository is worth that.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from PIL import Image

from imgio.core import decoders, raw_libraw, raw_macos
from imgio.core.convert import Destination, Format, Status
from imgio.core.convert import convert as convert_file

decoders.register()

DARWIN_ONLY = pytest.mark.skipif(sys.platform != "darwin", reason="RAW decoding is macOS only")


def convert(source, fmt, quality=90):
    """These tests are about the decoder, so outputs stay beside the source."""
    return convert_file(source, fmt, quality, Destination.BESIDE)


@pytest.fixture
def big_endian_tiff(tmp_path):
    """A TIFF carrying a rotated orientation, a Make and an ICC profile.

    ImageIO picks decoders by content, not by name, so a .dng path exercises
    the same develop path a camera file takes: developments, profile, EXIF and
    orientation all come back through the same calls.
    """
    path = tmp_path / "scan.dng"
    image = Image.new("RGB", (60, 40), (20, 90, 140))
    exif = Image.Exif()
    exif[0x010F] = "Leaf"
    exif[0x0110] = "Aptus"
    exif[0x0112] = 6
    image.save(path, format="TIFF", exif=exif.tobytes())
    image.close()
    return path


def test_every_raw_extension_is_offered_and_routed_to_the_raw_decoder():
    for suffix in decoders.RAW_SUFFIXES:
        assert suffix in decoders.SUPPORTED_SUFFIXES
        assert decoders.is_supported(Path(f"photo{suffix.upper()}"))
        assert decoders.is_raw(Path(f"photo{suffix.upper()}"))


def test_finished_images_are_not_sent_to_the_raw_decoder():
    for name in ("photo.jpg", "photo.png", "photo.heic", "photo.tif"):
        assert not decoders.is_raw(Path(name))
        assert decoders.is_supported(Path(name))


def test_unavailable_reason_is_none_where_raw_works():
    if sys.platform != "darwin":
        pytest.skip("this machine develops camera files through ImageIO")
    assert decoders.raw_unavailable_reason() is None


def test_imageio_is_preferred_where_it_exists(monkeypatch):
    monkeypatch.setattr(raw_macos, "unavailable_reason", lambda: None)
    monkeypatch.setattr(raw_libraw, "unavailable_reason", lambda: None)

    assert decoders._raw_backend() is raw_macos


def test_rawpy_stands_in_where_imageio_does_not(monkeypatch):
    monkeypatch.setattr(raw_macos, "unavailable_reason", lambda: "Camera RAW needs macOS ImageIO")
    monkeypatch.setattr(raw_libraw, "unavailable_reason", lambda: None)

    assert decoders._raw_backend() is raw_libraw


def test_the_missing_dependency_is_named_when_no_backend_works(monkeypatch):
    monkeypatch.setattr(raw_macos, "unavailable_reason", lambda: "Camera RAW needs macOS ImageIO")
    monkeypatch.setattr(
        raw_libraw, "unavailable_reason", lambda: "Camera RAW support (rawpy) is not installed"
    )

    assert decoders.raw_unavailable_reason() == "Camera RAW support (rawpy) is not installed"


def test_a_system_with_neither_pipeline_says_so(monkeypatch):
    monkeypatch.setattr(raw_macos, "unavailable_reason", lambda: "Camera RAW needs macOS ImageIO")
    monkeypatch.setattr(raw_libraw, "unavailable_reason", lambda: "Camera RAW needs another platform")

    assert decoders.raw_unavailable_reason() == "Camera RAW is not supported on this system"


def test_a_camera_file_on_an_unsupported_platform_is_failed_not_skipped(tmp_path, monkeypatch):
    source = tmp_path / "photo.cr2"
    source.write_bytes(b"II*\x00 not really a raw")
    monkeypatch.setattr(
        decoders, "raw_unavailable_reason", lambda: "Camera RAW support (rawpy) is not installed"
    )

    result = convert(source, Format.JPG, 90)

    assert result.status is Status.FAILED
    assert result.message == "Camera RAW support (rawpy) is not installed"
    assert not (tmp_path / "photo.jpg").exists()


@DARWIN_ONLY
def test_develop_path_writes_beside_the_source_with_profile_and_exif(big_endian_tiff):
    result = convert(big_endian_tiff, Format.JPG, 90)

    assert result.status is Status.CONVERTED
    assert result.output == big_endian_tiff.with_suffix(".jpg")
    with Image.open(result.output) as written:
        assert written.format == "JPEG"
        assert written.size == (40, 60)  # orientation 6 is turned upright
        assert written.info.get("icc_profile")
        exif = written.getexif()
        assert exif.get(0x010F) == "Leaf"
        assert not exif.get(0x0112)  # rotation is baked in, so no tag to repeat it


@DARWIN_ONLY
def test_a_broken_camera_file_is_reported_not_raised(tmp_path):
    source = tmp_path / "broken.nef"
    source.write_bytes(b"\x00" * 2048)

    result = convert(source, Format.JPG, 90)

    assert result.status is Status.FAILED
    assert result.message
    assert not list(tmp_path.glob("*.jpg"))


@DARWIN_ONLY
@pytest.mark.skipif(not os.environ.get("IMGIO_RAW_FIXTURE"), reason="no camera file offered")
def test_a_real_camera_file_develops_at_full_resolution(tmp_path):
    source = Path(os.environ["IMGIO_RAW_FIXTURE"])
    copy = tmp_path / source.name
    copy.write_bytes(source.read_bytes())

    result = convert(copy, Format.JPG, 90)

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.format == "JPEG"
        assert min(written.size) > 1000
        assert written.info.get("icc_profile")
        assert written.getexif().get(0x010F)


LIBRAW_ONLY = pytest.mark.skipif(
    raw_libraw.unavailable_reason() is not None, reason="rawpy is not installed here"
)


@LIBRAW_ONLY
@pytest.mark.skipif(not os.environ.get("IMGIO_RAW_FIXTURE"), reason="no camera file offered")
def test_the_libraw_path_develops_and_uprights_a_camera_file(tmp_path):
    """The backend Windows uses, exercised on whichever camera file is offered."""
    source = Path(os.environ["IMGIO_RAW_FIXTURE"])

    image = raw_libraw.decode(source)

    assert image.mode == "RGB"
    assert min(image.size) > 1000
    assert image.info.get("icc_profile")
    exif = Image.Exif()
    exif.load(image.info["exif"])
    # libraw turns the picture upright itself, so the tag never says otherwise.
    assert exif.get(0x0112) == 1
    image.close()
