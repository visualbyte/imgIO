"""Persisted settings (PRD F9 to F11, F33, F34).

Four values: the output format, the JPG quality, where outputs go, and the
output size. They are written the moment they change, so there is no OK button,
and they are read back at launch.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal

from .core.convert import CONVERTED_FOLDER_NAME, Destination, Format
from .core.scale import Scale, ScaleMode

ORGANISATION = "imgIO"
APPLICATION = "imgIO"

DEFAULT_FORMAT = Format.JPG
DEFAULT_QUALITY = 90
DEFAULT_DESTINATION = Destination.FOLDER


def _stored_int(store: QSettings, key: str, fallback: int) -> int:
    try:
        return int(store.value(key, fallback))
    except (TypeError, ValueError):
        return fallback


class Settings(QObject):
    """Current format and quality, saved as soon as either changes."""

    changed = Signal()

    def __init__(self, store: QSettings | None = None) -> None:
        super().__init__()
        self._store = store or QSettings(ORGANISATION, APPLICATION)

    @property
    def format(self) -> Format:
        stored = str(self._store.value("output/format", DEFAULT_FORMAT.value))
        try:
            return Format(stored)
        except ValueError:
            return DEFAULT_FORMAT

    @format.setter
    def format(self, value: Format) -> None:
        if value is self.format:
            return
        self._store.setValue("output/format", value.value)
        self._store.sync()
        self.changed.emit()

    @property
    def quality(self) -> int:
        stored = self._store.value("output/quality", DEFAULT_QUALITY)
        try:
            return max(1, min(100, int(stored)))
        except (TypeError, ValueError):
            return DEFAULT_QUALITY

    @quality.setter
    def quality(self, value: int) -> None:
        value = max(1, min(100, int(value)))
        if value == self.quality:
            return
        self._store.setValue("output/quality", value)
        self._store.sync()
        self.changed.emit()

    def summary(self) -> str:
        """The one line under the drop zone, e.g. "Converts to JPG, quality 90 · into converted_imgIO"."""
        if self.format is Format.JPG:
            line = f"Converts to JPG, quality {self.quality}"
        else:
            line = "Converts to PNG"
        line = f"{line} · {self.destination_text()}"
        size = self.scale.summary()
        return f"{line} · {size}" if size else line

    @property
    def scale(self) -> Scale:
        mode = str(self._store.value("size/mode", ScaleMode.ORIGINAL.value))
        try:
            mode = ScaleMode(mode)
        except ValueError:
            mode = ScaleMode.ORIGINAL
        return Scale(
            mode=mode,
            long_edge=_stored_int(self._store, "size/long_edge", 2048),
            box_width=_stored_int(self._store, "size/box_width", 1920),
            box_height=_stored_int(self._store, "size/box_height", 1080),
        ).normalised()

    @scale.setter
    def scale(self, value: Scale) -> None:
        value = value.normalised()
        if value == self.scale:
            return
        self._store.setValue("size/mode", value.mode.value)
        self._store.setValue("size/long_edge", value.long_edge)
        self._store.setValue("size/box_width", value.box_width)
        self._store.setValue("size/box_height", value.box_height)
        self._store.sync()
        self.changed.emit()

    @property
    def destination(self) -> Destination:
        stored = str(self._store.value("output/destination", DEFAULT_DESTINATION.value))
        try:
            return Destination(stored)
        except ValueError:
            return DEFAULT_DESTINATION

    @destination.setter
    def destination(self, value: Destination) -> None:
        if value is self.destination:
            return
        self._store.setValue("output/destination", value.value)
        self._store.sync()
        self.changed.emit()

    @property
    def custom_folder(self) -> Path | None:
        stored = str(self._store.value("output/custom_folder", "") or "").strip()
        return Path(stored) if stored else None

    @custom_folder.setter
    def custom_folder(self, value: Path | str | None) -> None:
        text = str(Path(value)) if value else ""
        current = str(self.custom_folder) if self.custom_folder else ""
        if text == current:
            return
        self._store.setValue("output/custom_folder", text)
        self._store.sync()
        self.changed.emit()

    def destination_text(self) -> str:
        """Where the next drop will land, in the words the window uses."""
        if self.destination is Destination.BESIDE:
            return "beside the original"
        folder = self.custom_folder
        if self.destination is Destination.CUSTOM and folder is not None:
            return f"into {folder.name or folder}"
        return f"into {CONVERTED_FOLDER_NAME}"
