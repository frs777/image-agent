import base64
import io

import pytest
from PIL import Image

from image_agent.adapters.upscale import UpscaleAdapter
from image_agent.intent import ImageIntent
from image_agent.models import ModelInfo


def png_bytes(size=(4, 3)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 40, 10)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def upscale_image(self, model, image, options):
        self.calls.append((model, image, options))
        return self.response


def test_upscale_adapter_encodes_source_as_png_and_saves_result(tmp_path):
    source = tmp_path / "source.jpg"
    Image.new("RGB", (4, 3), (10, 20, 30)).save(source, format="JPEG")
    output = tmp_path / "upscaled.png"
    encoded = base64.b64encode(png_bytes((8, 6))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(output),
    })
    model = ModelInfo("RealESRGAN-x4plus", labels=("upscaling", "image"), downloaded=True)

    result = UpscaleAdapter(client).execute(intent, model)

    assert result.model_id == "RealESRGAN-x4plus"
    assert (result.width, result.height, result.format) == (8, 6, "PNG")
    sent_model, sent_image, sent_options = client.calls[0]
    assert sent_model == "RealESRGAN-x4plus"
    assert sent_image.startswith(b"\x89PNG\r\n\x1a\n")
    assert sent_options == {}


def test_upscale_rejects_models_without_upscaling_label(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({"operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png")})
    client = FakeClient({"data": []})

    with pytest.raises(ValueError, match="downloaded upscaling"):
        UpscaleAdapter(client).execute(intent, ModelInfo("SD-Turbo", labels=("image",), downloaded=True))
    assert client.calls == []


def test_native_realesrgan_x4plus_accepts_its_fixed_scale_without_api_option(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png"),
        "upscale_factor": 4.0,
    })
    encoded = base64.b64encode(png_bytes((16, 12))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    model = ModelInfo(
        "RealESRGAN-x4plus", labels=("upscaling",), downloaded=True,
        checkpoints={"main": "amd/realesrgan-x4plus:RealESRGAN_x4plus.pth"},
    )

    result = UpscaleAdapter(client).execute(intent, model)

    assert (result.width, result.height) == (16, 12)
    assert client.calls[0][2] == {}


def test_native_realesrgan_x4plus_rejects_non_native_scale(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png"),
        "upscale_factor": 2.0,
    })
    client = FakeClient({"data": []})
    model = ModelInfo(
        "RealESRGAN-x4plus", labels=("upscaling",), downloaded=True,
        checkpoints={"main": "amd/realesrgan-x4plus:RealESRGAN_x4plus.pth"},
    )

    with pytest.raises(ValueError, match="fixed native upscale factor 4x"):
        UpscaleAdapter(client).execute(intent, model)
    assert client.calls == []


def test_upscale_factor_requires_explicit_model_option_support(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png"),
        "upscale_factor": 2.0,
    })
    client = FakeClient({"data": []})
    model = ModelInfo("RealESRGAN-x4plus", labels=("upscaling",), downloaded=True)

    with pytest.raises(ValueError, match="does not declare"):
        UpscaleAdapter(client).execute(intent, model)
    assert client.calls == []


def test_upscale_rejects_bad_backend_image_response(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({"operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png")})
    model = ModelInfo("RealESRGAN-x4plus", labels=("upscaling",), downloaded=True)

    with pytest.raises(ValueError):
        UpscaleAdapter(FakeClient({"data": [{"b64_json": "not-base64!"}]})).execute(intent, model)


def test_upscale_factor_is_forwarded_when_model_metadata_declares_support(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png"),
        "upscale_factor": 2.0,
    })
    encoded = base64.b64encode(png_bytes((8, 6))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    model = ModelInfo(
        "NoiseModel", labels=("upscaling",), downloaded=True,
        recipe_options={"upscale_factor": {"minimum": 1.0, "maximum": 4.0}},
    )

    UpscaleAdapter(client).execute(intent, model)

    assert client.calls[0][2] == {"upscale_factor": 2.0}


def test_upscale_rejects_factor_outside_declared_model_range(tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(png_bytes())
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(source), "output_path": str(tmp_path / "out.png"),
        "upscale_factor": 5.0,
    })
    client = FakeClient({"data": []})
    model = ModelInfo(
        "NoiseModel", labels=("upscaling",), downloaded=True,
        recipe_options={"upscale_factor": {"minimum": 1.0, "maximum": 4.0}},
    )

    with pytest.raises(ValueError, match="exceeds the model maximum"):
        UpscaleAdapter(client).execute(intent, model)
    assert client.calls == []


def test_upscale_does_not_modify_source_image(tmp_path):
    source = tmp_path / "source.png"
    original = png_bytes()
    source.write_bytes(original)
    output = tmp_path / "out.png"
    intent = ImageIntent.from_mapping({"operation": "upscale", "input_path": str(source), "output_path": str(output)})
    encoded = base64.b64encode(png_bytes((8, 6))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    model = ModelInfo("RealESRGAN-x4plus", labels=("upscaling",), downloaded=True)

    UpscaleAdapter(client).execute(intent, model)

    assert source.read_bytes() == original
    assert output.exists()
