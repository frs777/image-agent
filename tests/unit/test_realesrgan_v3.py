from pathlib import Path

import pytest
from PIL import Image

from image_agent.adapters.realesrgan_v3 import RealESRGANV3Upscaler

MODEL_DIR = Path(__file__).parents[2] / "models" / "realesrgan"
MODEL = MODEL_DIR / "realesr-general-x4v3.pth"
WDN_MODEL = MODEL_DIR / "realesr-general-wdn-x4v3.pth"


@pytest.mark.parametrize("scale", [2, 3, 4, 8, 16])
def test_realesrgan_v3_runs_local_checkpoint_at_requested_scale(tmp_path, scale):
    if not MODEL.is_file() or not WDN_MODEL.is_file():
        pytest.skip("Real-ESRGAN v3 checkpoints are not present")
    for module in ("torch", "numpy", "cv2"):
        pytest.importorskip(module, reason="install the optional realesrgan extra for checkpoint inference")

    source = tmp_path / "source.png"
    output = tmp_path / f"upscaled-{scale}x.png"
    Image.new("RGB", (8, 6), (80, 120, 160)).save(source)

    result = RealESRGANV3Upscaler().upscale(
        source, output, outscale=scale, denoise_strength=0.5
    )

    with Image.open(output) as image:
        assert image.size == (8 * scale, 6 * scale)
        assert image.format == "PNG"
    assert result == output
    assert source.is_file()


@pytest.mark.parametrize("strength", [-0.01, 1.01, float("nan")])
def test_realesrgan_v3_rejects_invalid_denoise_strength(tmp_path, strength):
    if not MODEL.is_file() or not WDN_MODEL.is_file():
        pytest.skip("Real-ESRGAN v3 checkpoints are not present")

    source = tmp_path / "source.png"
    Image.new("RGB", (4, 3), "red").save(source)

    with pytest.raises(ValueError, match="denoise_strength"):
        RealESRGANV3Upscaler().upscale(
            source, tmp_path / "out.png", outscale=2, denoise_strength=strength
        )


def test_realesrgan_v3_never_overwrites_existing_output(tmp_path):
    if not MODEL.is_file() or not WDN_MODEL.is_file():
        pytest.skip("Real-ESRGAN v3 checkpoints are not present")

    source = tmp_path / "source.png"
    output = tmp_path / "existing.png"
    Image.new("RGB", (4, 3), "red").save(source)
    output.write_bytes(b"preserve-me")

    with pytest.raises(FileExistsError):
        RealESRGANV3Upscaler().upscale(source, output, outscale=2)

    assert output.read_bytes() == b"preserve-me"


@pytest.mark.parametrize("outscale", [True, "2", None])
def test_realesrgan_v3_rejects_non_numeric_outscale_with_type_error(outscale):
    with pytest.raises(TypeError, match="outscale must be a number"):
        RealESRGANV3Upscaler._validate_outscale(outscale)


@pytest.mark.parametrize("outscale", [0, float("nan")])
def test_realesrgan_v3_rejects_out_of_range_outscale_with_value_error(outscale):
    with pytest.raises(ValueError, match="outscale must be"):
        RealESRGANV3Upscaler._validate_outscale(outscale)


@pytest.mark.parametrize(
    ("checkpoint", "exception"),
    [([], TypeError), ({}, ValueError), ({"params": []}, TypeError)],
)
def test_realesrgan_v3_validates_checkpoint_structure(checkpoint, exception):
    class FakeTorch:
        @staticmethod
        def load(path, *, map_location, weights_only):
            assert path == Path("checkpoint.pth")
            assert map_location == "cpu"
            assert weights_only is True
            return checkpoint

    with pytest.raises(exception, match="checkpoint|params"):
        RealESRGANV3Upscaler._load_weights(FakeTorch, Path("checkpoint.pth"))


def test_realesrgan_reports_memory_exhaustion_as_resource_error(monkeypatch, tmp_path):
    from image_agent.resources import ImageResourceError

    source = tmp_path / "source.png"
    Image.new("RGB", (4, 3), "red").save(source)
    upscaler = RealESRGANV3Upscaler()
    monkeypatch.setattr(upscaler, "validate", lambda **kwargs: None)
    monkeypatch.setattr(upscaler, "_runtime", lambda: (_ for _ in ()).throw(MemoryError("oom")))

    with pytest.raises(ImageResourceError, match="Real-ESRGAN.*available memory"):
        upscaler.upscale(source, tmp_path / "out.png", outscale=2)


def test_realesrgan_resolves_wheel_data_directory_before_source_tree(
    monkeypatch, tmp_path
):
    import sysconfig

    installed_root = tmp_path / "venv"
    installed_model_dir = (
        installed_root / "share" / "image-agent" / "models" / "realesrgan"
    )
    installed_model_dir.mkdir(parents=True)
    (installed_model_dir / "realesr-general-x4v3.pth").write_bytes(b"general")
    (installed_model_dir / "realesr-general-wdn-x4v3.pth").write_bytes(b"wdn")
    monkeypatch.setattr(sysconfig, "get_path", lambda name: str(installed_root))

    upscaler = RealESRGANV3Upscaler()

    assert upscaler.model_path == installed_model_dir / "realesr-general-x4v3.pth"
    assert upscaler.wdn_model_path == installed_model_dir / "realesr-general-wdn-x4v3.pth"
    upscaler.validate()
