"""Image validation and placement.

Only raster formats the PPTX renderer can embed are accepted. Aspect ratio is
always preserved: images are fitted inside their slot, never stretched.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from app.core.errors import ValidationFailed

MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 40_000_000
SUPPORTED = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "GIF": "image/gif",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
    "WEBP": "image/webp",
}


@dataclass(frozen=True)
class ImageInfo:
    payload: bytes
    mime_type: str
    extension: str
    width_px: int
    height_px: int


def validate_image(data: bytes, filename: str) -> ImageInfo:
    if not data:
        raise ValidationFailed("The uploaded image is empty.")
    if len(data) > MAX_BYTES:
        raise ValidationFailed("Images must be 12 MB or smaller.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            image_format = (image.format or "").upper()
            if width * height > MAX_PIXELS:
                raise ValidationFailed("The image resolution is too large.")
            if image_format == "WEBP":
                converted = io.BytesIO()
                image.convert("RGBA").save(converted, format="PNG")
                return ImageInfo(converted.getvalue(), "image/png", "png", width, height)
            if image_format not in SUPPORTED:
                raise ValidationFailed(
                    f"Unsupported image format: {image_format or 'unknown'}. "
                    "Use PNG, JPEG, GIF, BMP or TIFF."
                )
            extension = {
                "PNG": "png",
                "JPEG": "jpg",
                "GIF": "gif",
                "BMP": "bmp",
                "TIFF": "tiff",
            }[image_format]
            return ImageInfo(data, SUPPORTED[image_format], extension, width, height)
    except UnidentifiedImageError as exc:
        raise ValidationFailed(
            f"'{filename}' is not a readable image. SVG and PDF files are not supported."
        ) from exc


def fit_box(
    width_px: int, height_px: int, box_w: float, box_h: float
) -> tuple[float, float, float, float]:
    """Return x, y, w, h that fit the image inside the box, centred, aspect kept."""
    if width_px <= 0 or height_px <= 0:
        return 0.0, 0.0, box_w, box_h
    scale = min(box_w / width_px, box_h / height_px)
    width = width_px * scale
    height = height_px * scale
    return (box_w - width) / 2, (box_h - height) / 2, width, height
