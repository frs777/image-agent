from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from io import BytesIO
from math import isfinite
from os import PathLike
from pathlib import Path

from PIL import Image

from .resources import ensure_available_memory, translate_memory_errors
from .storage import OutputWriter


@dataclass(frozen=True, slots=True)
class ImageInfo:
    width: int
    height: int
    format: str
    mode: str
    file_size_bytes: int


def upscale_preset_plan(preset: str) -> dict[str, object]:
    """Return one Real-ESRGAN inference with the requested final output scale."""
    normalized = preset.strip().casefold()
    raw_factor = normalized.removesuffix("x").replace(",", ".")
    try:
        factor = float(raw_factor)
    except ValueError as exc:
        raise ValueError("Upscale factor must be a finite number greater than 1x") from exc
    if not isfinite(factor) or factor <= 1:
        raise ValueError("Upscale factor must be a finite number greater than 1x")
    canonical = f"{factor:.15g}x"
    return {"preset": canonical, "outscale": factor}


def available_output_formats() -> tuple[str, ...]:
    """Return every output encoder available in the current Pillow runtime."""
    Image.init()
    return tuple(sorted(Image.SAVE))


# Raster/texture image formats only. Pillow also exposes document and container
# writers (PDF, EPS, HDF5, etc.); those are intentionally not offered as images.
_IMAGE_OUTPUT_FORMATS = (
    "PNG", "JPEG", "WEBP", "AVIF", "BMP", "GIF", "TIFF", "ICO",
    "JPEG2000", "TGA", "DDS", "DIB", "PCX", "PPM", "QOI", "SGI",
)


def available_image_output_formats() -> tuple[str, ...]:
    """Return supported graphical formats, excluding document/container writers."""
    Image.init()
    return tuple(name for name in _IMAGE_OUTPUT_FORMATS if name in Image.SAVE)


_OUTPUT_EXTENSIONS = {
    "PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "AVIF": ".avif",
    "BMP": ".bmp", "GIF": ".gif", "TIFF": ".tiff", "ICO": ".ico",
    "JPEG2000": ".jp2", "TGA": ".tga", "DDS": ".dds", "DIB": ".dib",
    "PCX": ".pcx", "PPM": ".ppm", "QOI": ".qoi",
    "SGI": ".sgi",
}


def preferred_output_extension(output_format: str) -> str:
    """Return a filename extension recognized by Pillow for the image format."""
    normalized = output_format.strip().upper()
    if normalized in {"JPG", "JPE"}:
        normalized = "JPEG"
    try:
        extension = _OUTPUT_EXTENSIONS[normalized]
    except KeyError as exc:
        raise ValueError(f"Unsupported image output format: {output_format!r}") from exc
    if Image.registered_extensions().get(extension) != normalized:
        raise ValueError(f"No registered extension for image output format: {normalized}")
    return extension


class ImageInspector:
    def inspect(self, path: str | PathLike[str]) -> ImageInfo:
        image_path = Path(path)
        with Image.open(image_path) as image:
            if image.format is None:
                raise ValueError(f"Image format could not be identified: {image_path}")
            info = ImageInfo(
                width=image.width,
                height=image.height,
                format=image.format,
                mode=image.mode,
                file_size_bytes=image_path.stat().st_size,
            )
            image.verify()
            return info


@dataclass(frozen=True, slots=True)
class CompressionResult:
    path: Path
    limit_met: bool
    original_size_bytes: int
    file_size_bytes: int


class ImageProcessor:
    def __init__(self, writer: OutputWriter | None = None) -> None:
        self._writer = writer or OutputWriter()

    @translate_memory_errors("resize")
    def resize(
        self,
        input_path: str | PathLike[str],
        output_path: str | PathLike[str],
        width: int,
        height: int,
    ) -> Path:
        _validate_dimensions(width, height)
        _check_image_memory(input_path, (width, height), bytes_per_pixel=4, operation="resize")
        with Image.open(input_path) as source:
            source.load()
            output_format = _format_from_path(output_path, source.format)
            result = source.resize((width, height), Image.Resampling.LANCZOS)
            result = _prepare_for_format(result, output_format)
            return self._save_new(result, output_path, output_format)

    @translate_memory_errors("convert")
    def convert(
        self,
        input_path: str | PathLike[str],
        output_path: str | PathLike[str],
        output_format: str,
    ) -> Path:
        normalized_format = _normalize_format(output_format)
        path_format = _format_from_path(output_path, normalized_format)
        if Path(output_path).suffix and path_format != normalized_format:
            raise ValueError(
                f"Output path format {path_format!r} does not match requested format {normalized_format!r}"
            )
        _check_image_memory(input_path, None, bytes_per_pixel=4, operation="convert")
        with Image.open(input_path) as source:
            source.load()
            result = _prepare_for_format(source, normalized_format)
            return self._save_new(result, output_path, normalized_format)

    @translate_memory_errors("palette conversion")
    def quantize(
        self,
        input_path: str | PathLike[str],
        output_path: str | PathLike[str],
        colors: int,
    ) -> Path:
        if isinstance(colors, bool) or not isinstance(colors, int) or not 2 <= colors <= 256:
            raise ValueError("colors must be an integer between 2 and 256")

        _check_image_memory(input_path, None, bytes_per_pixel=8, operation="palette conversion")
        with Image.open(input_path) as source:
            source.load()
            output_format = _format_from_path(output_path, "PNG")
            alpha = source.getchannel("A") if "A" in source.getbands() else None
            quantized = source.convert("RGB").quantize(
                colors=colors,
                method=Image.Quantize.MEDIANCUT,
            ).convert("RGB")
            if alpha is not None:
                quantized.putalpha(alpha)
            result = _prepare_for_format(quantized, output_format)
            return self._save_new(result, output_path, output_format)

    @translate_memory_errors("compression")
    def compress(
        self,
        input_path: str | PathLike[str],
        output_path: str | PathLike[str],
        max_bytes: int,
    ) -> CompressionResult:
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
            raise ValueError("max_bytes must be a positive integer")

        output_format = _format_from_path(output_path, None)
        if output_format not in {"PNG", "JPEG", "WEBP"}:
            raise ValueError("Compression supports PNG, JPEG and WEBP output")

        original_size = Path(input_path).stat().st_size
        _check_image_memory(input_path, None, bytes_per_pixel=8, operation="compression")
        with Image.open(input_path) as source:
            source.load()
            prepared = _prepare_for_format(source, output_format)
            candidates = _compression_candidates(prepared, output_format)

        selected: bytes | None = None
        smallest: bytes | None = None
        for candidate in candidates:
            if smallest is None or len(candidate) < len(smallest):
                smallest = candidate
            if len(candidate) <= max_bytes:
                selected = candidate
                break

        if selected is None:
            selected = smallest
        if selected is None:
            raise ValueError("No valid compressed image candidate was produced")

        output = self._writer.write_new(output_path, selected)
        return CompressionResult(
            path=output,
            limit_met=len(selected) <= max_bytes,
            original_size_bytes=original_size,
            file_size_bytes=len(selected),
        )

    def _save_new(
        self,
        image: Image.Image,
        output_path: str | PathLike[str],
        output_format: str,
    ) -> Path:
        buffer = BytesIO()
        image.save(buffer, format=output_format)
        return self._writer.write_new(output_path, buffer.getvalue())


def _validate_dimensions(width: int, height: int) -> None:
    for name, value in (("width", width), ("height", height)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")


def _normalize_format(output_format: str) -> str:
    if not isinstance(output_format, str) or not output_format.strip():
        raise ValueError("output_format must be a non-empty string")
    normalized = output_format.strip().upper()
    if normalized in {"JPG", "JPE"}:
        normalized = "JPEG"
    Image.init()
    if normalized not in Image.SAVE:
        raise ValueError(f"Unsupported output image format: {output_format!r}")
    return normalized


def _format_from_path(output_path: str | PathLike[str], fallback: str | None) -> str:
    suffix = Path(output_path).suffix.lower()
    if suffix:
        format_name = Image.registered_extensions().get(suffix)
        if format_name:
            return _normalize_format(format_name)
        raise ValueError(f"Cannot determine output image format from path: {output_path}")
    if fallback:
        return _normalize_format(fallback)
    raise ValueError(f"Cannot determine output image format from path: {output_path}")


def _prepare_for_format(image: Image.Image, output_format: str) -> Image.Image:
    if output_format in {"JPEG", "BMP"}:
        if "A" in image.getbands() or (image.mode in {"P", "LA"} and "transparency" in image.info):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        if image.mode not in {"RGB", "L"}:
            return image.convert("RGB")
    if output_format == "GIF" and image.mode not in {"P", "L"}:
        return image.convert("RGBA").quantize(method=Image.Quantize.FASTOCTREE)
    return image


def _compression_candidates(image: Image.Image, output_format: str) -> Iterator[bytes]:
    if output_format == "PNG":
        buffer = BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        yield buffer.getvalue()
        colors = (256, 128, 64, 32, 16, 8, 4, 2)
        for count in colors:
            if image.mode in {"RGBA", "LA"} or "A" in image.getbands():
                reduced = image.convert("RGBA").quantize(
                    colors=count, method=Image.Quantize.FASTOCTREE
                )
            else:
                reduced = image.convert("RGB").quantize(
                    colors=count, method=Image.Quantize.MEDIANCUT
                )
            buffer = BytesIO()
            reduced.save(buffer, format="PNG", optimize=True)
            yield buffer.getvalue()
        return

    qualities = range(100, 19, -5)
    for quality in qualities:
        buffer = BytesIO()
        options = {"quality": quality, "optimize": True}
        if output_format == "JPEG":
            options["progressive"] = True
            image.convert("RGB").save(buffer, format="JPEG", **options)
        else:
            image.save(buffer, format="WEBP", **options)
        yield buffer.getvalue()


def _check_image_memory(
    input_path: str | PathLike[str],
    output_size: tuple[int, int] | None,
    *,
    bytes_per_pixel: int,
    operation: str,
) -> None:
    """Compare a minimum decoded working-set estimate with live memory headroom."""
    with Image.open(input_path) as source:
        source_pixels = source.width * source.height
    target_pixels = source_pixels if output_size is None else output_size[0] * output_size[1]
    required = (source_pixels + target_pixels) * bytes_per_pixel
    ensure_available_memory(required, operation)
