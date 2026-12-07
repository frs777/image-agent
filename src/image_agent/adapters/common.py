from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

from ..image_ops import ImageInfo, ImageInspector
from ..models import ModelInfo
from ..resources import ensure_available_memory, translate_memory_errors
from ..results import ImageResult
from ..storage import OutputWriter

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def require_output_path(value: str | None) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("output_path is required for image execution")
    path = Path(value)
    if path.suffix and path.suffix.lower() != ".png":
        raise ValueError("Lemonade image adapters produce PNG; output_path must use .png")
    return path


def decode_png_response(response: Mapping[str, Any]) -> bytes:
    if not isinstance(response, Mapping):
        raise TypeError("Lemonade image response must be an object")
    data = response.get("data")
    if not isinstance(data, list) or len(data) != 1:
        raise ValueError("Lemonade image response must contain exactly one result")
    item = data[0]
    if not isinstance(item, Mapping):
        raise TypeError("Lemonade image response data[0] must be an object")
    if "b64_json" not in item:
        raise ValueError("Lemonade image response is missing data[0].b64_json")
    encoded = item["b64_json"]
    if not isinstance(encoded, str):
        raise TypeError("Lemonade image response b64_json must be a string")
    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Lemonade returned invalid base64 image data") from exc
    if not image_bytes.startswith(PNG_SIGNATURE):
        raise ValueError("Lemonade image response is not a PNG")
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            if image.format != "PNG":
                raise ValueError("Lemonade image response is not a PNG")
            image.verify()
    except (OSError, UnidentifiedImageError) as exc:
        raise ValueError("Lemonade returned a corrupt PNG image") from exc
    return image_bytes


@translate_memory_errors("generation output normalization")
def normalize_png_dimensions(image_bytes: bytes, width: int, height: int) -> bytes:
    """Return a PNG at the requested dimensions, preserving transparency."""
    with Image.open(BytesIO(image_bytes)) as source:
        if source.size == (width, height):
            return image_bytes
        required = (source.width * source.height + width * height) * 4
        ensure_available_memory(required, "generation output normalization")
        source.load()

        image = source
        if source.mode == "P":
            image = source.convert("RGBA" if "transparency" in source.info else "RGB")
        elif source.mode == "1":
            image = source.convert("L")
        elif source.mode not in {"L", "LA", "RGB", "RGBA"}:
            image = source.convert("RGBA" if "A" in source.getbands() else "RGB")

        resized = image.resize((width, height), Image.Resampling.LANCZOS)
        output = BytesIO()
        resized.save(output, format="PNG")
        return output.getvalue()


def write_image_result(
    image_bytes: bytes,
    output_path: Path,
    model: ModelInfo,
    writer: OutputWriter,
    inspector: ImageInspector,
) -> ImageResult:
    saved_path = writer.write_new(output_path, image_bytes)
    info: ImageInfo = inspector.inspect(saved_path)
    if info.format != "PNG":
        raise ValueError("Saved Lemonade image is not PNG")
    return ImageResult(
        path=saved_path,
        model_id=model.id,
        width=info.width,
        height=info.height,
        format=info.format,
        mode=info.mode,
        file_size_bytes=info.file_size_bytes,
    )
