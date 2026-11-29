"""Where outputs land (PRD F33).

The default is a `converted_imgIO` folder beside each source. Two other choices
exist in Settings: beside the original, and one folder the user picks. An
existing folder is reused, never duplicated, and nothing is ever overwritten.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QSettings

from imgio.core.convert import (
    CONVERTED_FOLDER_NAME,
    Destination,
    Format,
    Status,
    convert,
    output_directory,
)
from imgio.settings import DEFAULT_DESTINATION, Settings


def make_png(path: Path, size=(24, 18), colour=(20, 120, 200)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, colour)
    image.save(path)
    image.close()
    return path


def test_default_writes_into_a_new_folder_beside_the_source(tmp_path):
    source = make_png(tmp_path / "photo.png")

    result = convert(source, Format.JPG, 90)

    assert result.status is Status.CONVERTED
    assert result.output == tmp_path / CONVERTED_FOLDER_NAME / "photo.jpg"
    assert result.output.exists()
    assert source.exists()


def test_an_existing_folder_is_reused_rather_than_duplicated(tmp_path):
    source = make_png(tmp_path / "photo.png")
    existing = tmp_path / CONVERTED_FOLDER_NAME
    existing.mkdir()
    (existing / "earlier.jpg").write_bytes(b"keep me")

    result = convert(source, Format.JPG, 90)

    assert result.output == existing / "photo.jpg"
    assert (existing / "earlier.jpg").read_bytes() == b"keep me"
    assert not (tmp_path / f"{CONVERTED_FOLDER_NAME} (1)").exists()


def test_a_name_already_in_the_folder_gets_the_next_number(tmp_path):
    source = make_png(tmp_path / "photo.png")
    folder = tmp_path / CONVERTED_FOLDER_NAME
    folder.mkdir()
    make_png(folder / "photo.jpg")

    result = convert(source, Format.JPG, 90)

    assert result.output == folder / "photo (1).jpg"


def test_beside_the_original_writes_next_to_the_source(tmp_path):
    source = make_png(tmp_path / "photo.png")

    result = convert(source, Format.JPG, 90, Destination.BESIDE)

    assert result.output == tmp_path / "photo.jpg"
    assert not (tmp_path / CONVERTED_FOLDER_NAME).exists()


def test_a_chosen_folder_is_used_and_made_when_missing(tmp_path):
    source = make_png(tmp_path / "album" / "photo.png")
    chosen = tmp_path / "exports" / "today"

    result = convert(source, Format.PNG, 90, Destination.CUSTOM, chosen)

    assert result.status is Status.CONVERTED
    assert result.output == chosen / "photo.png"
    assert result.output.exists()
    assert not (tmp_path / "album" / CONVERTED_FOLDER_NAME).exists()


def test_two_sources_with_the_same_name_do_not_collide_in_a_chosen_folder(tmp_path):
    first = make_png(tmp_path / "monday" / "photo.png", colour=(200, 10, 10))
    second = make_png(tmp_path / "tuesday" / "photo.png", colour=(10, 10, 200))
    chosen = tmp_path / "exports"

    one = convert(first, Format.JPG, 90, Destination.CUSTOM, chosen)
    two = convert(second, Format.JPG, 90, Destination.CUSTOM, chosen)

    assert one.output == chosen / "photo.jpg"
    assert two.output == chosen / "photo (1).jpg"


def test_a_chosen_destination_without_a_folder_falls_back_to_the_default(tmp_path):
    source = tmp_path / "photo.png"

    assert output_directory(source, Destination.CUSTOM, None) == tmp_path / CONVERTED_FOLDER_NAME
    assert output_directory(source, Destination.FOLDER, tmp_path / "ignored") == (
        tmp_path / CONVERTED_FOLDER_NAME
    )


def test_a_destination_that_cannot_be_made_fails_that_file_only(tmp_path):
    """A file where the folder should go: one drop fails, the rest still convert."""
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / CONVERTED_FOLDER_NAME).write_bytes(b"I am in the way")
    first = make_png(blocked / "photo.png")
    second = make_png(tmp_path / "elsewhere" / "photo.png")

    failed = convert(first, Format.JPG, 90)
    fine = convert(second, Format.JPG, 90)

    assert failed.status is Status.FAILED
    assert failed.message
    assert failed.output is None
    assert fine.status is Status.CONVERTED
    assert fine.output.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="chmod does not deny writes on Windows")
def test_a_folder_that_refuses_writes_says_so(tmp_path):
    folder = tmp_path / CONVERTED_FOLDER_NAME
    folder.mkdir()
    folder.chmod(0o500)  # read and execute, no write
    source = make_png(tmp_path / "photo.png")
    try:
        result = convert(source, Format.JPG, 90)
    finally:
        folder.chmod(0o700)

    assert result.status is Status.FAILED
    assert result.message == "Can't write to this folder"
    assert not list(folder.iterdir())


# -- settings ---------------------------------------------------------------


def make_settings(tmp_path) -> Settings:
    return Settings(QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat))


def test_the_default_destination_is_the_new_folder(tmp_path):
    settings = make_settings(tmp_path)

    assert settings.destination is DEFAULT_DESTINATION is Destination.FOLDER
    assert settings.custom_folder is None
    assert settings.summary().endswith(f" · into {CONVERTED_FOLDER_NAME}")


def test_the_destination_and_the_chosen_folder_are_remembered(tmp_path):
    chosen = tmp_path / "exports"
    settings = make_settings(tmp_path)
    settings.custom_folder = chosen
    settings.destination = Destination.CUSTOM

    reopened = make_settings(tmp_path)

    assert reopened.destination is Destination.CUSTOM
    assert reopened.custom_folder == chosen
    assert reopened.summary().endswith(" · into exports")


def test_the_summary_names_each_destination(tmp_path):
    settings = make_settings(tmp_path)
    assert settings.summary().endswith(" · into converted_imgIO")

    settings.destination = Destination.BESIDE
    assert settings.summary().endswith(" · beside the original")

    settings.custom_folder = tmp_path / "pick-me"
    settings.destination = Destination.CUSTOM
    assert settings.summary().endswith(" · into pick-me")


def test_a_stored_value_that_makes_no_sense_falls_back_to_the_default(tmp_path):
    store = QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat)
    store.setValue("output/destination", "SOMEWHERE")
    settings = Settings(store)

    assert settings.destination is DEFAULT_DESTINATION


def test_clearing_the_chosen_folder_returns_to_the_default_in_the_summary(tmp_path):
    settings = make_settings(tmp_path)
    settings.custom_folder = tmp_path / "exports"
    settings.destination = Destination.CUSTOM

    settings.custom_folder = None

    assert settings.custom_folder is None
    assert settings.summary().endswith(f" · into {CONVERTED_FOLDER_NAME}")
