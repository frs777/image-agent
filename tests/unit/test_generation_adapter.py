import base64
import io

import pytest
from PIL import Image

from image_agent.adapters.generation import GenerationAdapter
from image_agent.intent import ImageIntent
from image_agent.lemonade import RequestCancellation
from image_agent.models import ModelInfo


def png_bytes(size=(5, 4)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (20, 80, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.async_calls = []

    def generate_image(self, model, prompt, options):
        self.calls.append((model, prompt, options))
        return self.response

    def generate_image_async(self, model, prompt, options, *, cancellation):
        self.async_calls.append((model, prompt, options, cancellation))
        return self.response


def test_generation_adapter_decodes_png_saves_and_inspects_actual_output(tmp_path):
    encoded = base64.b64encode(png_bytes()).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    output = tmp_path / "generated.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "niebieski ptak", "output_path": str(output),
        "width": 5, "height": 4, "steps": 3, "cfg_scale": 2.5, "seed": 9,
    })
    model = ModelInfo(
        "SD-Turbo", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0, "seed": 0},
    )

    result = GenerationAdapter(client).execute(intent, model)

    assert output.read_bytes() == png_bytes()
    assert (result.width, result.height, result.format) == (5, 4, "PNG")
    assert result.model_id == "SD-Turbo"
    assert client.calls == [("SD-Turbo", "niebieski ptak", {
        "size": "5x4", "steps": 3, "cfg_scale": 2.5, "seed": 9,
    })]


def test_sd_cpp_generation_uses_cancellable_native_job_api(tmp_path):
    encoded = base64.b64encode(png_bytes()).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    output = tmp_path / "generated.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "niebieski ptak", "output_path": str(output),
    })
    model = ModelInfo("SD-Turbo", labels=("image",), recipe="sd-cpp", downloaded=True)
    cancellation = RequestCancellation()

    GenerationAdapter(client).execute(intent, model, cancellation=cancellation)

    assert client.calls == []
    assert client.async_calls == [("SD-Turbo", "niebieski ptak", {}, cancellation)]
    assert output.read_bytes() == png_bytes()


def test_generation_rejects_model_without_downloaded_image_capability(tmp_path):
    client = FakeClient({"data": []})
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": str(tmp_path / "a.png")})

    with pytest.raises(ValueError, match="downloaded image"):
        GenerationAdapter(client).execute(intent, ModelInfo("chat", labels=("chat",), downloaded=True))
    assert client.calls == []


def test_generation_rejects_upscaler_even_if_it_has_image_label(tmp_path):
    client = FakeClient({"data": []})
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": str(tmp_path / "a.png")})

    with pytest.raises(ValueError, match="downloaded image"):
        GenerationAdapter(client).execute(
            intent, ModelInfo("RealESRGAN", labels=("image", "upscaling"), downloaded=True)
        )
    assert client.calls == []


def test_generation_rejects_invalid_base64_and_non_png_payload(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": str(tmp_path / "a.png")})
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True)

    for encoded in ("!invalid!", base64.b64encode(b"not png").decode()):
        with pytest.raises(ValueError):
            GenerationAdapter(FakeClient({"data": [{"b64_json": encoded}]})).execute(intent, model)


def test_generation_requires_one_result_and_an_output_path():
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True)
    missing_output = ImageIntent.from_mapping({"operation": "generate", "prompt": "test"})
    with pytest.raises(ValueError, match="output_path"):
        GenerationAdapter(FakeClient({"data": []})).execute(missing_output, model)

    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": "/tmp/out.png"})
    with pytest.raises(ValueError, match="exactly one"):
        GenerationAdapter(FakeClient({"data": [{"b64_json": "a"}, {"b64_json": "b"}]})).execute(intent, model)


def test_generation_rejects_non_png_output_extension(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": str(tmp_path / "out.jpg")})
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True)

    with pytest.raises(ValueError, match="must use .png"):
        GenerationAdapter(FakeClient({"data": []})).execute(intent, model)


def test_generation_rejects_only_one_dimension_before_backend_call(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "test", "output_path": str(tmp_path / "out.png"), "width": 128})
    client = FakeClient({"data": []})
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True)

    with pytest.raises(ValueError, match="both width and height"):
        GenerationAdapter(client).execute(intent, model)
    assert client.calls == []


def test_generation_rejects_parameters_not_declared_by_selected_model(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "test", "output_path": str(tmp_path / "out.png"),
        "width": 512, "height": 512, "steps": 4, "seed": 7,
    })
    model = ModelInfo(
        "SDXL-Turbo", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0},
    )
    client = FakeClient({"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})

    with pytest.raises(ValueError, match="seed.*not declared"):
        GenerationAdapter(client).execute(intent, model)
    assert client.calls == []


def test_generation_adapter_normalizes_backend_dimensions_to_explicit_request(tmp_path):
    encoded = base64.b64encode(png_bytes((320, 512))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    output = tmp_path / "generated-300x480.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "niebieski ptak",
        "output_path": str(output),
        "width": 300,
        "height": 480,
    })
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True,
                      recipe_options={"width": 512, "height": 512})

    result = GenerationAdapter(client).execute(intent, model)

    with Image.open(output) as saved:
        assert saved.size == (300, 480)
    assert (result.width, result.height, result.format) == (300, 480, "PNG")


def test_generation_adapter_preserves_native_dimensions_without_explicit_size(tmp_path):
    encoded = base64.b64encode(png_bytes((320, 512))).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    output = tmp_path / "generated-native.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "niebieski ptak",
        "output_path": str(output),
    })
    model = ModelInfo("SD-Turbo", labels=("image",), downloaded=True)

    result = GenerationAdapter(client).execute(intent, model)

    with Image.open(output) as saved:
        assert saved.size == (320, 512)
    assert (result.width, result.height) == (320, 512)


def test_generation_dimension_normalization_preserves_transparency(tmp_path):
    image = Image.new("RGBA", (320, 512), (20, 80, 160, 0))
    image.putpixel((0, 0), (255, 0, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode()
    client = FakeClient({"data": [{"b64_json": encoded}]})
    output = tmp_path / "generated-transparent.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "transparent icon",
        "output_path": str(output),
        "width": 300,
        "height": 480,
    })

    GenerationAdapter(client).execute(
        intent,
        ModelInfo("SD-Turbo", labels=("image",), downloaded=True,
                  recipe_options={"width": 512, "height": 512}),
    )

    with Image.open(output) as saved:
        assert saved.size == (300, 480)
        assert "A" in saved.getbands()
        assert saved.getchannel("A").getextrema()[1] > 0


def test_decode_png_response_requires_mapping_payload():
    from image_agent.adapters.common import decode_png_response

    with pytest.raises(TypeError, match="response must be an object"):
        decode_png_response(None)


def test_decode_png_response_requires_string_base64_field():
    from image_agent.adapters.common import decode_png_response

    with pytest.raises(TypeError, match="b64_json must be a string"):
        decode_png_response({"data": [{"b64_json": 123}]})


def test_generation_rejects_dimensions_above_explicit_hard_model_constraints(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "large image",
        "output_path": str(tmp_path / "large.png"), "width": 2048, "height": 1024,
    })
    client = FakeClient({"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})
    model = ModelInfo(
        "bounded-model", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512},
        raw={"image_constraints": {"max_width": 1024, "max_height": 2048, "max_pixels": 2_000_000}},
    )

    with pytest.raises(ValueError, match="max_width.*1024"):
        GenerationAdapter(client).execute(intent, model)

    assert client.calls == []


def test_generation_does_not_treat_soft_pixel_cap_as_hard_limit(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "large image",
        "output_path": str(tmp_path / "large.png"), "width": 1200, "height": 1200,
    })
    client = FakeClient({"data": [{"b64_json": base64.b64encode(png_bytes((1200, 1200))).decode()}]})
    model = ModelInfo(
        "soft-cap-model", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512, "soft_pixel_cap": 262144},
    )

    with pytest.warns(UserWarning, match="advisory soft_pixel_cap=262144"):
        result = GenerationAdapter(client).execute(intent, model)

    assert client.calls[0][2]["size"] == "1200x1200"
    assert (result.width, result.height) == (1200, 1200)


def test_generation_options_do_not_impose_an_application_wide_pixel_cap(tmp_path):
    from image_agent.adapters.generation import build_generation_options

    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "very large image",
        "output_path": str(tmp_path / "huge.png"), "width": 20000, "height": 20000,
    })
    model = ModelInfo(
        "unbounded-model", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512},
    )

    assert build_generation_options(intent, model)["size"] == "20000x20000"


def test_generation_normalization_checks_live_memory_before_resizing(monkeypatch):
    from image_agent.adapters.common import normalize_png_dimensions
    from image_agent.resources import ImageResourceError

    monkeypatch.setattr("image_agent.resources.available_memory_bytes", lambda: 1)

    with pytest.raises(ImageResourceError, match="generation output normalization requires at least"):
        normalize_png_dimensions(png_bytes((64, 64)), 4096, 4096)


def test_soft_pixel_cap_is_reported_as_advisory_not_enforced(tmp_path):
    from image_agent.adapters.generation import generation_advisories

    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "large image",
        "output_path": str(tmp_path / "large.png"), "width": 1200, "height": 1200,
    })
    model = ModelInfo(
        "SDXL-Turbo", labels=("image",), downloaded=True,
        recipe_options={"width": 512, "height": 512, "soft_pixel_cap": 1_048_576},
    )

    warnings = generation_advisories(intent, model)

    assert len(warnings) == 1
    assert "advisory soft_pixel_cap=1048576" in warnings[0]
    assert "will not silently reduce" in warnings[0]

def test_sdxl_base_generation_uses_euler_a_sampler_by_default(tmp_path):
    client = FakeClient({"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "red apple",
        "output_path": str(tmp_path / "sdxl-base.png"),
    })
    model = ModelInfo(
        "SDXL-Base-1.0",
        labels=("image",),
        downloaded=True,
        recipe_options={"width": 1024, "height": 1024, "steps": 20, "cfg_scale": 7.5},
    )

    GenerationAdapter(client).execute(intent, model)

    assert client.calls == [(
        "SDXL-Base-1.0",
        "red apple",
        {"sample_method": "euler_a"},
    )]


def test_sdxl_turbo_does_not_receive_sdxl_base_sampler_override(tmp_path):
    client = FakeClient({"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "red apple",
        "output_path": str(tmp_path / "sdxl-turbo.png"),
    })
    model = ModelInfo(
        "SDXL-Turbo",
        labels=("image",),
        downloaded=True,
        recipe_options={"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0},
    )

    GenerationAdapter(client).execute(intent, model)

    assert client.calls == [("SDXL-Turbo", "red apple", {})]
