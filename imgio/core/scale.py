"""Output size (PRD F34).

Two ways to ask for smaller pixels, both borrowed from Lightroom's export
dialog: one number for the long edge, or a box the photo has to fit inside.
Neither crops, and neither enlarges: a photo that is already small enough is
left exactly as it is. That is Lightroom's "Don't Enlarge", and it is always on
here, because upscaling a photograph to make a bigger file helps nobody.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from PIL import Image

#: A size below this is a typo, not a request.
MIN_EDGE = 16

#: Lightroom caps the long edge at 65 000 px; we cap at 30 000, which is beyond
#: any camera and still inside what Pillow and both file formats can hold.
MAX_EDGE = 30_000

#: The long-edge values worth one click: phone screens, 1440p, 1080p, retina
#: 2K, and a full-size copy without the camera's spare pixels.
COMMON_SIZES = (1080, 1440, 1920, 2048, 2560, 3840)


class ScaleMode(str, Enum):
    ORIGINAL = "ORIGINAL"
    LONG_EDGE = "LONG_EDGE"
    BOX = "BOX"


@dataclass(frozen=True)
class Scale:
    """What the user asked for, in pixels, and nothing else."""

    mode: ScaleMode = ScaleMode.ORIGINAL
    long_edge: int = 2048
    box_width: int = 1920
    box_height: int = 1080

    def normalised(self) -> Scale:
        """Clamp every number to something a photo can actually be."""
        return Scale(
            mode=self.mode if isinstance(self.mode, ScaleMode) else ScaleMode.ORIGINAL,
            long_edge=_clamp(self.long_edge, 2048),
            box_width=_clamp(self.box_width, 1920),
            box_height=_clamp(self.box_height, 1080),
        )

    def target(self, width: int, height: int) -> tuple[int, int] | None:
        """The size to write, or None when this image is already small enough."""
        if width < 1 or height < 1:
            return None
        scale = self.normalised()
        if scale.mode is ScaleMode.ORIGINAL:
            return None
        if scale.mode is ScaleMode.LONG_EDGE:
            longest = max(width, height)
            if longest <= scale.long_edge:
                return None
            factor = scale.long_edge / longest
        else:
            if width <= scale.box_width and height <= scale.box_height:
                return None
            factor = min(scale.box_width / width, scale.box_height / height)

        target = (_at_least_one(width * factor), _at_least_one(height * factor))
        if target == (width, height):
            return None
        return target

    def apply(self, image: Image.Image) -> tuple[Image.Image, bool]:
        """Resize in one Lanczos pass. Returns the image and whether it changed."""
        target = self.target(*image.size)
        if target is None:
            return image, False
        resized = image.resize(target, Image.Resampling.LANCZOS)
        resized.info.update(image.info)
        return resized, True

    def summary(self) -> str:
        """The fragment the stage line shows, or "" when nothing is asked."""
        scale = self.normalised()
        if scale.mode is ScaleMode.LONG_EDGE:
            return f"long edge {scale.long_edge} px"
        if scale.mode is ScaleMode.BOX:
            return f"inside {scale.box_width} × {scale.box_height} px"
        return ""


def _clamp(value, fallback: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(MIN_EDGE, min(MAX_EDGE, number))


def _at_least_one(value: float) -> int:
    return max(1, round(value))
