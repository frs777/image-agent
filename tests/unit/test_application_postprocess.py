from pathlib import Path

from PIL import Image

from image_agent.application import ImageApplication
from image_agent.config import AppConfig


class LocalV3Upscaler:
    def __init__(self):
        self.calls = []
        self.validations = []

    def validate(self, *, outscales=(2, 3, 4), denoise_strength=0.5):
        self.validations.append((tuple(outscales), denoise_strength))

    def upscale(self, input_path, output_path, *, outscale, denoise_strength=0.5):
        with Image.open(input_path) as source:
            source.load()
            result = source.resize(
                (round(source.width * outscale), round(source.height * outscale))
            )
            result.save(output_path, format="PNG")
        self.calls.append((outscale, denoise_strength))
        return Path(output_path)


class FakeClient:
    def get_models(self):
        raise AssertionError("local Real-ESRGAN v3 must not query Lemonade models")


def make_app(tmp_path):
    upscaler = LocalV3Upscaler()
    app = ImageApplication(
        client=FakeClient(),
        config=AppConfig(output_dir=str(tmp_path / "out")),
        realesrgan_upscaler=upscaler,
    )
    return app, upscaler


def test_process_file_2x_uses_native_v3_outscale_2(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), "red").save(source)
    original = source.read_bytes()
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), resize_preset="2x")

    with Image.open(result.output_path) as output:
        assert output.size == (16, 12)
    assert upscaler.calls == [(2, 0.5)]
    assert result.model_id == "realesr-general-x4v3"
    assert result.adapter_id == "local.realesrgan_v3"
    assert source.read_bytes() == original


def test_process_file_3x_uses_native_v3_outscale_3(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), "green").save(source)
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), resize_preset="3x")

    with Image.open(result.output_path) as output:
        assert output.size == (24, 18)
    assert upscaler.calls == [(3, 0.5)]


def test_process_file_8x_runs_x4_then_x2_without_late_resize(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), "blue").save(source)
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), resize_preset="8x", denoise_strength=0.8)

    with Image.open(result.output_path) as output:
        assert output.size == (64, 48)
    assert upscaler.calls == [(4, 0.8), (2, 0.8)]


def test_process_file_format_only_converts_without_upscaler(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGBA", (8, 6), (10, 20, 30, 0)).save(source)
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), output_format="jpeg")

    with Image.open(result.output_path) as output:
        assert output.format == "JPEG"
        assert output.size == (8, 6)
    assert upscaler.calls == []


def test_process_file_exact_dimensions_uses_512_defaults_when_requested(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (16, 12), "green").save(source)
    app, upscaler = make_app(tmp_path)

    preview = app.process_file(str(source), resize_dimensions=(512, 512), dry_run=True)

    assert preview.status == "dry_run"
    assert not Path(preview.output_path).exists()
    result = app.process_file(str(source), resize_dimensions=(512, 512))

    with Image.open(result.output_path) as output:
        assert output.size == (512, 512)
    assert upscaler.calls == []


def test_process_file_dry_run_reports_local_model_without_loading_it(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), "red").save(source)
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), resize_preset="3x", dry_run=True)

    assert result.status == "dry_run"
    assert result.model_id == "realesr-general-x4v3"
    assert result.adapter_id == "local.realesrgan_v3"
    assert result.details["upscale_plan"] == {"preset": "3x", "inference_scales": [3]}
    assert upscaler.calls == []


def test_default_application_uses_the_downloaded_real_esrgan_v3_weights(tmp_path):
    from image_agent.adapters.realesrgan_v3 import RealESRGANV3Upscaler

    upscaler = RealESRGANV3Upscaler()
    if not upscaler.model_path.is_file() or not upscaler.wdn_model_path.is_file():
        import pytest

        pytest.skip("Real-ESRGAN v3 checkpoints are not present")
    import pytest

    for module in ("torch", "numpy", "cv2"):
        pytest.importorskip(
            module,
            reason="install the optional realesrgan extra for checkpoint inference",
        )

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (30, 90, 150)).save(source)
    app = ImageApplication(config=AppConfig(output_dir=str(tmp_path / "out")))

    result = app.process_file(str(source), resize_preset="3x")

    assert result.status == "completed"
    assert result.model_id == "realesr-general-x4v3"
    assert result.adapter_id == "local.realesrgan_v3"
    with Image.open(result.output_path) as output:
        assert output.size == (24, 18)


def test_process_file_custom_5_5x_runs_x4_then_fractional_pass(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), "purple").save(source)
    app, upscaler = make_app(tmp_path)

    result = app.process_file(str(source), resize_preset="5.5x")

    with Image.open(result.output_path) as output:
        assert output.size == (44, 33)
    assert upscaler.calls == [(4, 0.5), (1.375, 0.5)]
    assert result.details["upscale_passes"] == 2


def test_default_application_runs_custom_5_5x_with_real_realesrgan_weights(tmp_path):
    import pytest

    from image_agent.adapters.realesrgan_v3 import RealESRGANV3Upscaler

    upscaler = RealESRGANV3Upscaler()
    if not upscaler.model_path.is_file() or not upscaler.wdn_model_path.is_file():
        pytest.skip("Real-ESRGAN v3 checkpoints are not present")
    for module in ("torch", "numpy", "cv2"):
        pytest.importorskip(
            module,
            reason="install the optional realesrgan extra for checkpoint inference",
        )

    source = tmp_path / "source-custom.png"
    Image.new("RGB", (8, 6), (30, 90, 150)).save(source)
    app = ImageApplication(config=AppConfig(output_dir=str(tmp_path / "out")))

    result = app.process_file(str(source), resize_preset="5.5x")

    assert result.status == "completed"
    assert result.details["width"] == 44
    assert result.details["height"] == 33
    assert result.details["upscale_passes"] == 2
