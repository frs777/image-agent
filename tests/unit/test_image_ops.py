from pathlib import Path

import pytest
from PIL import Image

from image_agent.image_ops import ImageInspector, ImageProcessor

FIXTURES = Path(__file__).parents[1] / "fixtures" / "images"
RGB = FIXTURES / "sample-rgb.png"
ALPHA = FIXTURES / "sample-alpha.png"


def test_inspector_reports_actual_image_metadata():
    info = ImageInspector().inspect(RGB)

    assert (info.width, info.height) == (16, 12)
    assert info.format == "PNG"
    assert info.mode == "RGB"
    assert info.file_size_bytes == RGB.stat().st_size


def test_resize_writes_exact_dimensions_and_preserves_source(tmp_path):
    output = tmp_path / "resized.png"
    source_before = RGB.read_bytes()

    ImageProcessor().resize(RGB, output, 31, 7)

    with Image.open(output) as result:
        assert result.size == (31, 7)
        assert result.format == "PNG"
    assert RGB.read_bytes() == source_before


def test_convert_rgba_to_jpeg_composites_alpha_safely(tmp_path):
    output = tmp_path / "converted.jpg"

    ImageProcessor().convert(ALPHA, output, "JPEG")

    with Image.open(output) as result:
        assert result.format == "JPEG"
        assert result.mode == "RGB"
        assert result.size == (16, 12)


def test_resize_rgba_to_jpeg_composites_alpha_safely(tmp_path):
    output = tmp_path / "resized.jpg"

    ImageProcessor().resize(ALPHA, output, 24, 18)

    with Image.open(output) as result:
        assert result.format == "JPEG"
        assert result.mode == "RGB"
        assert result.size == (24, 18)


def test_convert_to_png_preserves_transparency(tmp_path):
    output = tmp_path / "converted.png"

    ImageProcessor().convert(ALPHA, output, "PNG")

    with Image.open(output) as result:
        assert result.mode == "RGBA"
        assert result.getpixel((0, 0))[3] == 0


def test_quantize_limits_rgb_palette_to_requested_colors(tmp_path):
    output = tmp_path / "quantized.png"

    ImageProcessor().quantize(RGB, output, 8)

    with Image.open(output) as result:
        assert len(result.convert("RGB").getcolors(maxcolors=1000)) <= 8


def test_quantize_preserves_alpha_channel(tmp_path):
    output = tmp_path / "quantized-alpha.png"

    ImageProcessor().quantize(ALPHA, output, 8)

    with Image.open(output) as result:
        assert result.mode == "RGBA"
        assert result.getpixel((0, 0))[3] == 0
        assert len(result.convert("RGB").getcolors(maxcolors=1000)) <= 8


def test_image_processor_does_not_overwrite_existing_output(tmp_path):
    output = tmp_path / "existing.png"
    output.write_bytes(b"keep-me")

    with pytest.raises(FileExistsError):
        ImageProcessor().resize(RGB, output, 10, 10)

    assert output.read_bytes() == b"keep-me"


@pytest.mark.parametrize("width,height", [(0, 10), (10, 0), (-1, 10)])
def test_resize_rejects_invalid_dimensions(tmp_path, width, height):
    with pytest.raises(ValueError):
        ImageProcessor().resize(RGB, tmp_path / "bad.png", width, height)


def test_quantize_rejects_invalid_color_count(tmp_path):
    with pytest.raises(ValueError):
        ImageProcessor().quantize(RGB, tmp_path / "bad.png", 1)


def test_inspector_rejects_corrupt_image(tmp_path):
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not-an-image")

    with pytest.raises((OSError, ValueError)):
        ImageInspector().inspect(corrupt)


def test_jpeg_conversion_uses_white_background_for_transparent_pixels(tmp_path):
    output = tmp_path / "opaque.jpg"
    ImageProcessor().convert(ALPHA, output, "jpeg")

    with Image.open(output) as result:
        red, green, blue = result.convert("RGB").getpixel((0, 0))
        assert sum((red, green, blue)) / 3 >= 245


def test_convert_rejects_unknown_image_format(tmp_path):
    with pytest.raises(ValueError, match="Unsupported"):
        ImageProcessor().convert(RGB, tmp_path / "unknown.foo", "NOT-A-FORMAT")


def test_resize_rejects_unknown_output_extension(tmp_path):
    with pytest.raises(ValueError, match="Cannot determine"):
        ImageProcessor().resize(RGB, tmp_path / "result.unknown", 10, 10)


def test_processor_reports_missing_input_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        ImageProcessor().resize(tmp_path / "missing.png", tmp_path / "out.png", 10, 10)


def test_convert_rejects_path_extension_that_conflicts_with_requested_format(tmp_path):
    with pytest.raises(ValueError, match="does not match"):
        ImageProcessor().convert(RGB, tmp_path / "wrong.jpg", "PNG")


def test_quantize_preserves_palette_png_transparency(tmp_path):
    source = tmp_path / "palette-transparent.png"
    image = Image.new("P", (2, 1))
    image.putpalette([255, 0, 0, 0, 255, 0] + [0, 0, 0] * 254)
    image.putdata([0, 1])
    image.info["transparency"] = 0
    image.save(source, format="PNG")
    output = tmp_path / "palette-quantized.png"

    ImageProcessor().quantize(source, output, 2)

    with Image.open(output) as result:
        assert result.convert("RGBA").getpixel((0, 0))[3] == 0
        assert result.convert("RGBA").getpixel((1, 0))[3] == 255


def test_compress_saves_best_candidate_when_size_limit_cannot_be_met(tmp_path):
    source = tmp_path / "large.png"
    image = Image.effect_noise((256, 256), 100).convert("RGB")
    image.save(source)
    output = tmp_path / "compressed.png"

    result = ImageProcessor().compress(source, output, max_bytes=1)

    assert result.path == output
    assert result.limit_met is False
    assert result.file_size_bytes == output.stat().st_size
    assert result.file_size_bytes > 1
    with Image.open(output) as saved:
        assert saved.size == image.size
        assert saved.format == "PNG"


def test_compress_reports_when_limit_is_met_and_preserves_alpha(tmp_path):
    source = tmp_path / "alpha.png"
    Image.new("RGBA", (32, 32), (20, 80, 140, 0)).save(source)
    output = tmp_path / "compressed-alpha.png"

    result = ImageProcessor().compress(source, output, max_bytes=100_000)

    assert result.limit_met is True
    assert result.file_size_bytes == output.stat().st_size
    with Image.open(output) as saved:
        assert saved.mode in {"RGBA", "P"}
        assert saved.convert("RGBA").getpixel((0, 0))[3] == 0


def test_compress_never_overwrites_existing_output(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (16, 16), (30, 60, 90)).save(source)
    output = tmp_path / "existing.png"
    output.write_bytes(b"preserve-existing")

    with pytest.raises(FileExistsError):
        ImageProcessor().compress(source, output, max_bytes=10_000)

    assert output.read_bytes() == b"preserve-existing"


@pytest.mark.parametrize("max_bytes", [0, -1, True, 1.5])
def test_compress_rejects_invalid_byte_limit(tmp_path, max_bytes):
    with pytest.raises(ValueError):
        ImageProcessor().compress(RGB, tmp_path / "bad.png", max_bytes=max_bytes)


@pytest.mark.parametrize("suffix,format_name", [("jpg", "JPEG"), ("webp", "WEBP")])
def test_compress_supports_lossy_output_formats(tmp_path, suffix, format_name):
    source = tmp_path / "source.png"
    Image.effect_noise((32, 32), 80).convert("RGB").save(source)
    output = tmp_path / f"compressed.{suffix}"

    result = ImageProcessor().compress(source, output, max_bytes=100_000)

    assert result.limit_met is True
    with Image.open(output) as saved:
        assert saved.format == format_name
        assert saved.size == (32, 32)


def test_jpeg_conversion_initializes_pillow_save_plugins_in_a_fresh_process(tmp_path):
    import os
    import subprocess
    import sys

    output = tmp_path / "fresh-process.jpg"
    script = """
import sys
from PIL import Image
from image_agent.image_ops import ImageProcessor
assert not Image.SAVE
ImageProcessor().convert(sys.argv[1], sys.argv[2], "jpeg")
with Image.open(sys.argv[2]) as result:
    assert result.format == "JPEG"
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[2] / "src")}

    completed = subprocess.run(
        [sys.executable, "-c", script, str(RGB), str(output)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert output.is_file()


def test_inspector_reads_metadata_without_decoding_pixels(monkeypatch):
    def fail_decode(self, *args, **kwargs):
        raise AssertionError("metadata inspection must not decode image pixels")

    monkeypatch.setattr(Image.Image, "load", fail_decode)

    info = ImageInspector().inspect(RGB)

    assert (info.width, info.height, info.format) == (16, 12, "PNG")


def test_processor_reports_memory_exhaustion_without_claiming_success(monkeypatch, tmp_path):
    from image_agent.resources import ImageResourceError

    def fail_decode(self, *args, **kwargs):
        raise MemoryError("simulated allocation failure")

    monkeypatch.setattr(Image.Image, "load", fail_decode)

    with pytest.raises(ImageResourceError, match="convert.*available memory"):
        ImageProcessor().convert(RGB, tmp_path / "out.png", "PNG")


def test_processor_checks_live_memory_headroom_before_decoding(monkeypatch, tmp_path):
    from image_agent.resources import ImageResourceError

    monkeypatch.setattr("image_agent.resources.available_memory_bytes", lambda: 1)

    with pytest.raises(ImageResourceError, match="convert requires at least.*currently available"):
        ImageProcessor().convert(RGB, tmp_path / "out.png", "PNG")

def test_available_image_output_formats_excludes_document_and_non_image_encoders():
    from image_agent.image_ops import available_image_output_formats

    formats = available_image_output_formats()

    assert {"AVIF", "BMP", "GIF", "ICO", "JPEG", "JPEG2000", "PNG", "TIFF", "WEBP"} <= set(formats)
    assert not {"PDF", "EPS", "PS", "IM", "HDF5", "GRIB"} & set(formats)

@pytest.mark.parametrize(
    "format_name,extension",
    [
        ("PNG", ".png"), ("JPEG", ".jpg"), ("WEBP", ".webp"),
        ("AVIF", ".avif"), ("JPEG2000", ".jp2"), ("TIFF", ".tiff"),
        ("ICO", ".ico"), ("QOI", ".qoi"), ("DDS", ".dds"),
    ],
)
def test_graphic_output_format_has_a_registered_matching_extension(format_name, extension):
    from image_agent.image_ops import preferred_output_extension

    assert preferred_output_extension(format_name) == extension
