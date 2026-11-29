"""Settings window (PRD F9 to F11, F24)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QPalette
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core.convert import CONVERTED_FOLDER_NAME, Destination, Format
from ..core.scale import COMMON_SIZES, MAX_EDGE, MIN_EDGE, Scale, ScaleMode
from ..settings import Settings

QUALITY_HINT = "Lower quality means smaller files and more visible compression."
PNG_NOTE = "PNG is lossless, so there is no quality setting."
SIZE_HINT = "Photos are never enlarged and never cropped."


class SettingsWindow(QDialog):
    """Non-modal, saves on every change, no OK or Cancel."""

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("imgIO Settings")
        self.setModal(False)
        self.setMinimumWidth(320)

        self._settings = settings
        self._loading = False

        # -- output format ------------------------------------------------
        self._jpg = QRadioButton("JPG")
        self._png = QRadioButton("PNG")
        group = QButtonGroup(self)
        group.addButton(self._jpg)
        group.addButton(self._png)
        format_row = QHBoxLayout()
        format_row.addWidget(self._jpg)
        format_row.addWidget(self._png)
        format_row.addStretch(1)

        # -- quality ------------------------------------------------------
        self._quality = QSlider(Qt.Horizontal)
        self._quality.setRange(1, 100)
        self._quality.setSingleStep(1)
        self._quality.setPageStep(5)
        self._number = QSpinBox()
        self._number.setRange(1, 100)
        self._number.setFixedWidth(64)
        quality_row = QHBoxLayout()
        quality_row.addWidget(self._quality, 1)
        quality_row.addWidget(self._number)

        hint = QLabel(QUALITY_HINT)
        hint.setWordWrap(True)
        hint.setForegroundRole(QPalette.PlaceholderText)

        # The quality block and the PNG note never appear together: one of them
        # always applies, so no dead control is shown.
        self._quality_block = QWidget(self)
        quality_layout = QVBoxLayout(self._quality_block)
        quality_layout.setContentsMargins(0, 0, 0, 0)
        quality_layout.setSpacing(6)
        quality_layout.addWidget(QLabel("JPG quality"))
        quality_layout.addLayout(quality_row)
        quality_layout.addWidget(hint)

        self._png_note = QLabel(PNG_NOTE)
        self._png_note.setWordWrap(True)
        self._png_note.setForegroundRole(QPalette.PlaceholderText)

        output_box = QGroupBox("Output")
        output_layout = QVBoxLayout(output_box)
        output_layout.addWidget(QLabel("Format"))
        output_layout.addLayout(format_row)
        output_layout.addSpacing(6)
        output_layout.addWidget(self._quality_block)
        output_layout.addWidget(self._png_note)

        # -- destination ---------------------------------------------------
        self._into_folder = QRadioButton(f"New folder beside each image ({CONVERTED_FOLDER_NAME})")
        self._beside = QRadioButton("Beside the original")
        self._custom = QRadioButton("This folder:")
        destination_group = QButtonGroup(self)
        for button in (self._into_folder, self._beside, self._custom):
            destination_group.addButton(button)

        self._folder_label = QLabel()
        self._folder_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._folder_label.setWordWrap(True)
        self._choose = QPushButton("Choose…")
        folder_row = QHBoxLayout()
        folder_row.addSpacing(22)
        folder_row.addWidget(self._folder_label, 1)
        folder_row.addWidget(self._choose)

        destination_box = QGroupBox("Save to")
        destination_layout = QVBoxLayout(destination_box)
        destination_layout.addWidget(self._into_folder)
        destination_layout.addWidget(self._beside)
        destination_layout.addWidget(self._custom)
        destination_layout.addLayout(folder_row)

        # -- size ----------------------------------------------------------
        self._original_size = QRadioButton("Same as the original")
        self._long_edge = QRadioButton("Long edge:")
        self._long_edge_value = QSpinBox()
        self._long_edge_value.setRange(MIN_EDGE, MAX_EDGE)
        self._long_edge_value.setSuffix(" px")
        self._long_edge_value.setFixedWidth(110)
        self._common = QToolButton()
        self._common.setText("Common sizes")
        self._common.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self._common)
        for pixels in COMMON_SIZES:
            action = QAction(f"{pixels} px", menu)
            action.triggered.connect(lambda _checked=False, value=pixels: self._set_long_edge(value))
            menu.addAction(action)
        self._common.setMenu(menu)
        long_edge_row = QHBoxLayout()
        long_edge_row.addSpacing(22)
        long_edge_row.addWidget(self._long_edge_value)
        long_edge_row.addWidget(self._common)
        long_edge_row.addStretch(1)

        self._box = QRadioButton("Fit inside:")
        self._box_width = QSpinBox()
        self._box_height = QSpinBox()
        for box in (self._box_width, self._box_height):
            box.setRange(MIN_EDGE, MAX_EDGE)
            box.setSuffix(" px")
            box.setFixedWidth(110)
        box_row = QHBoxLayout()
        box_row.addSpacing(22)
        box_row.addWidget(self._box_width)
        box_row.addWidget(QLabel("×"))
        box_row.addWidget(self._box_height)
        box_row.addStretch(1)

        size_group = QButtonGroup(self)
        for button in (self._original_size, self._long_edge, self._box):
            size_group.addButton(button)

        size_hint = QLabel(SIZE_HINT)
        size_hint.setWordWrap(True)
        size_hint.setForegroundRole(QPalette.PlaceholderText)

        size_box = QGroupBox("Size")
        size_layout = QVBoxLayout(size_box)
        size_layout.addWidget(self._original_size)
        size_layout.addWidget(self._long_edge)
        size_layout.addLayout(long_edge_row)
        size_layout.addWidget(self._box)
        size_layout.addLayout(box_row)
        size_layout.addWidget(size_hint)

        # -- footer -------------------------------------------------------
        about = QLabel(f"imgIO {__version__} · No account. No tracking.")
        about.setForegroundRole(QPalette.PlaceholderText)
        close_button = QPushButton("Done")
        close_button.setDefault(True)
        close_button.clicked.connect(self.close)
        footer = QHBoxLayout()
        footer.addWidget(about)
        footer.addStretch(1)
        footer.addWidget(close_button)

        layout = QVBoxLayout(self)
        layout.addWidget(output_box)
        layout.addWidget(destination_box)
        layout.addWidget(size_box)
        layout.addStretch(1)
        layout.addLayout(footer)

        # -- wiring -------------------------------------------------------
        self._quality.valueChanged.connect(self._number.setValue)
        self._number.valueChanged.connect(self._quality.setValue)
        self._quality.valueChanged.connect(self._on_quality_changed)
        self._jpg.toggled.connect(self._on_format_changed)
        self._into_folder.toggled.connect(self._on_destination_changed)
        self._beside.toggled.connect(self._on_destination_changed)
        self._custom.toggled.connect(self._on_destination_changed)
        self._choose.clicked.connect(self._choose_folder)

        self._original_size.toggled.connect(self._on_size_changed)
        self._long_edge.toggled.connect(self._on_size_changed)
        self._box.toggled.connect(self._on_size_changed)
        self._long_edge_value.valueChanged.connect(self._on_size_changed)
        self._box_width.valueChanged.connect(self._on_size_changed)
        self._box_height.valueChanged.connect(self._on_size_changed)

        # Measure the taller JPG layout once, so switching format never changes
        # the window height; the slack goes below the group, not inside it.
        self._png_note.setVisible(False)
        self.setMinimumHeight(self.sizeHint().height())

        self._load()

    def _load(self) -> None:
        self._loading = True
        try:
            self._load_values()
        finally:
            self._loading = False

    def _load_values(self) -> None:
        current = self._settings.format
        self._jpg.setChecked(current is Format.JPG)
        self._png.setChecked(current is Format.PNG)
        self._quality.setValue(self._settings.quality)
        self._number.setValue(self._settings.quality)
        self._refresh_quality()

        destination = self._settings.destination
        self._into_folder.setChecked(destination is Destination.FOLDER)
        self._beside.setChecked(destination is Destination.BESIDE)
        self._custom.setChecked(destination is Destination.CUSTOM)
        self._refresh_destination()

        scale = self._settings.scale
        self._original_size.setChecked(scale.mode is ScaleMode.ORIGINAL)
        self._long_edge.setChecked(scale.mode is ScaleMode.LONG_EDGE)
        self._box.setChecked(scale.mode is ScaleMode.BOX)
        self._long_edge_value.setValue(scale.long_edge)
        self._box_width.setValue(scale.box_width)
        self._box_height.setValue(scale.box_height)
        self._refresh_size()

    def _on_format_changed(self, _checked: bool) -> None:
        self._settings.format = Format.JPG if self._jpg.isChecked() else Format.PNG
        self._refresh_quality()

    def _on_quality_changed(self, value: int) -> None:
        self._settings.quality = value

    def _refresh_quality(self) -> None:
        is_jpg = self._settings.format is Format.JPG
        self._quality_block.setVisible(is_jpg)
        self._png_note.setVisible(not is_jpg)

    # -- destination ------------------------------------------------------

    def _on_destination_changed(self, checked: bool) -> None:
        # Three radios share one handler; only the one just turned on matters.
        if self._loading or not checked:
            return
        if self._into_folder.isChecked():
            self._settings.destination = Destination.FOLDER
        elif self._beside.isChecked():
            self._settings.destination = Destination.BESIDE
        else:
            self._settings.destination = Destination.CUSTOM
            if self._settings.custom_folder is None:
                self._choose_folder()
                if self._settings.custom_folder is None:
                    # Nothing chosen: stay on the default rather than on a
                    # setting that cannot be honoured.
                    self._into_folder.setChecked(True)
        self._refresh_destination()

    def _choose_folder(self) -> None:
        start = self._settings.custom_folder
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Choose where converted images go",
            str(start) if start is not None else "",
        )
        if not chosen:
            return
        self._settings.custom_folder = Path(chosen)
        self._custom.setChecked(True)
        self._settings.destination = Destination.CUSTOM
        self._refresh_destination()

    def _refresh_destination(self) -> None:
        folder = self._settings.custom_folder
        choose_custom = self._settings.destination is Destination.CUSTOM
        if folder is not None:
            self._folder_label.setText(str(folder))
        else:
            self._folder_label.setText(f"No folder chosen, so {CONVERTED_FOLDER_NAME} is used")
        self._folder_label.setVisible(choose_custom)
        self._folder_label.setForegroundRole(
            QPalette.WindowText if folder is not None else QPalette.PlaceholderText
        )

    # -- size -------------------------------------------------------------

    def _on_size_changed(self, *_args) -> None:
        if self._loading:
            return
        self._settings.scale = Scale(
            mode=self._size_mode(),
            long_edge=self._long_edge_value.value(),
            box_width=self._box_width.value(),
            box_height=self._box_height.value(),
        )
        self._refresh_size()

    def _size_mode(self) -> ScaleMode:
        if self._long_edge.isChecked():
            return ScaleMode.LONG_EDGE
        if self._box.isChecked():
            return ScaleMode.BOX
        return ScaleMode.ORIGINAL

    def _set_long_edge(self, pixels: int) -> None:
        self._long_edge.setChecked(True)
        self._long_edge_value.setValue(pixels)

    def _refresh_size(self) -> None:
        mode = self._size_mode()
        self._long_edge_value.setEnabled(mode is ScaleMode.LONG_EDGE)
        self._common.setEnabled(mode is ScaleMode.LONG_EDGE)
        self._box_width.setEnabled(mode is ScaleMode.BOX)
        self._box_height.setEnabled(mode is ScaleMode.BOX)

    def show_and_raise(self) -> None:
        self._load()
        self.show()
        self.raise_()
        self.activateWindow()
