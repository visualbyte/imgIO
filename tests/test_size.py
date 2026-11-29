"""Output size (PRD F34).

Two requests are possible: one number for the long edge, or a box the photo must
fit inside. Both keep the photo's shape, and neither ever enlarges a photo that
is already small enough - Lightroom's "Don't Enlarge", always on here.
"""

from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QSettings

from imgio.core.convert import Destination, Format, Status, convert
from imgio.core.scale import MAX_EDGE, MIN_EDGE, Scale, ScaleMode
from imgio.settings import Settings


def make_image(path, size=(4000, 3000), mode="RGB", colour=(90, 60, 30)) -> object:
    image = Image.new(mode, size, colour)
    image.save(path, quality=95) if path.suffix in (".jpg", ".jpeg") else image.save(path)
    image.close()
    return path


def write_beside(source, fmt, scale):
    return convert(source, fmt, 90, Destination.BESIDE, None, scale)


# -- the arithmetic ---------------------------------------------------------


def test_the_default_asks_for_nothing():
    scale = Scale()

    assert scale.mode is ScaleMode.ORIGINAL
    assert scale.target(4000, 3000) is None
    assert scale.summary() == ""


def test_a_long_edge_keeps_the_shape_of_a_landscape_photo():
    scale = Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048)

    assert scale.target(4000, 3000) == (2048, 1536)


def test_a_long_edge_keeps_the_shape_of_a_portrait_photo():
    scale = Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048)

    assert scale.target(3000, 4000) == (1536, 2048)


def test_a_box_fits_inside_without_cropping():
    scale = Scale(mode=ScaleMode.BOX, box_width=1920, box_height=1080)

    assert scale.target(4000, 3000) == (1440, 1080)
    assert scale.target(1080, 4000) == (292, 1080)
    assert scale.target(1920, 1080) is None


def test_a_small_photo_is_never_enlarged():
    long_edge = Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048)
    box = Scale(mode=ScaleMode.BOX, box_width=1920, box_height=1080)

    assert long_edge.target(1200, 900) is None
    assert box.target(800, 600) is None


def test_silly_numbers_are_clamped_rather_than_crashing():
    small = Scale(mode=ScaleMode.LONG_EDGE, long_edge=0).normalised()
    huge = Scale(mode=ScaleMode.BOX, box_width=10**9, box_height=-5).normalised()

    assert small.long_edge == MIN_EDGE
    assert huge.box_width == MAX_EDGE
    assert huge.box_height == MIN_EDGE


def test_a_known_mode_is_required_and_a_stranger_falls_back():
    assert Scale(mode="NONSENSE").normalised().mode is ScaleMode.ORIGINAL


# -- writing files ----------------------------------------------------------


def test_a_long_edge_reaches_the_written_file(tmp_path):
    source = make_image(tmp_path / "big.png", (4000, 3000))

    result = write_beside(source, Format.JPG, Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048))

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.size == (2048, 1536)
    assert result.notes == []


def test_a_box_reaches_the_written_file(tmp_path):
    source = make_image(tmp_path / "big.png", (3000, 4000))

    result = write_beside(source, Format.JPG, Scale(mode=ScaleMode.BOX, box_width=1920, box_height=1080))

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.size == (810, 1080)


def test_png_keeps_transparency_when_it_is_resized(tmp_path):
    source = tmp_path / "logo.png"
    image = Image.new("RGBA", (1200, 800), (255, 0, 0, 0))
    image.paste((0, 128, 255, 255), (0, 0, 600, 800))
    image.save(source)
    image.close()

    result = write_beside(source, Format.PNG, Scale(mode=ScaleMode.LONG_EDGE, long_edge=600))

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.size == (600, 400)
        assert written.mode == "RGBA"
        assert written.getpixel((10, 10))[3] == 255
        assert written.getpixel((590, 10))[3] == 0


def test_a_photo_already_small_enough_is_left_alone_and_says_so(tmp_path):
    source = make_image(tmp_path / "small.png", (800, 600))

    result = write_beside(source, Format.JPG, Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048))

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.size == (800, 600)
    assert result.notes == ["Kept at original size"]


def test_the_original_size_mode_changes_nothing(tmp_path):
    source = make_image(tmp_path / "photo.png", (1200, 900))

    result = write_beside(source, Format.JPG, Scale())

    assert result.status is Status.CONVERTED
    with Image.open(result.output) as written:
        assert written.size == (1200, 900)
    assert result.notes == []


def test_exif_reports_the_new_size_after_resizing(tmp_path):
    source = tmp_path / "photo.jpg"
    image = Image.new("RGB", (2000, 1500), (10, 100, 200))
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    exif.get_ifd(0x8769)[0xA002] = 2000
    exif.get_ifd(0x8769)[0xA003] = 1500
    image.save(source, quality=95, exif=exif.tobytes())
    image.close()

    result = write_beside(source, Format.JPG, Scale(mode=ScaleMode.LONG_EDGE, long_edge=1000))

    with Image.open(result.output) as written:
        stored = written.getexif().get_ifd(0x8769)
        assert written.size == (1000, 750)
        assert stored[0xA002] == 1000
        assert stored[0xA003] == 750
        assert written.getexif().get(0x010F) == "Canon"


def test_the_shape_survives_rotation_and_resizing_together(tmp_path):
    source = tmp_path / "rotated.jpg"
    image = Image.new("RGB", (2000, 1000), (30, 130, 60))
    exif = Image.Exif()
    exif[0x0112] = 6  # stored landscape, shown portrait
    image.save(source, quality=95, exif=exif.tobytes())
    image.close()

    result = write_beside(source, Format.JPG, Scale(mode=ScaleMode.LONG_EDGE, long_edge=500))

    with Image.open(result.output) as written:
        assert written.size == (250, 500)  # upright first, then the long edge


# -- settings ---------------------------------------------------------------


def make_settings(tmp_path) -> Settings:
    return Settings(QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat))


def test_the_size_setting_is_remembered(tmp_path):
    settings = make_settings(tmp_path)
    settings.scale = Scale(mode=ScaleMode.BOX, box_width=1600, box_height=1200)

    reopened = make_settings(tmp_path)

    assert reopened.scale.mode is ScaleMode.BOX
    assert reopened.scale.box_width == 1600
    assert reopened.scale.box_height == 1200
    assert "inside 1600 × 1200 px" in reopened.summary()


def test_the_stage_line_names_the_size_only_when_one_is_asked_for(tmp_path):
    settings = make_settings(tmp_path)
    assert "long edge" not in settings.summary()

    settings.scale = Scale(mode=ScaleMode.LONG_EDGE, long_edge=2048)
    assert settings.summary().endswith(" · long edge 2048 px")


def test_a_stored_size_that_makes_no_sense_falls_back(tmp_path):
    store = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    store.setValue("size/mode", "SOMEWHERE")
    store.setValue("size/long_edge", "not a number")
    settings = Settings(store)

    assert settings.scale.mode is ScaleMode.ORIGINAL
    assert settings.scale.long_edge == 2048
