from pathlib import Path

import pytest
from PIL import Image

from image_agent.application import (
    ImageApplication,
    MissingParametersError,
)
from image_agent.intent import ImageIntent, ImageOperation


class FakeClient:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = 0

    def get_models(self):
        self.calls += 1
        return self.payloads.pop(0)


class FakeInterpreter:
    def __init__(self, intents):
        self.intents = list(intents)
        self.calls = []
        self.model_ids = []

    def interpret(self, text, catalog):
        self.calls.append((text, catalog))
        self.model_ids.append(getattr(self, "model_id", None))
        return self.intents.pop(0)


class FakeAdapter:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def execute(self, intent, model):
        self.calls.append((intent, model))
        return self.result


def payload(*models):
    return {"data": list(models)}


def test_pytest_uses_isolated_default_output_directory(tmp_path):
    from image_agent.config import AppConfig

    assert AppConfig.from_env().output_dir == str(tmp_path / "image-agent-test-output")


def model(model_id, labels):
    return {"id": model_id, "labels": labels, "downloaded": True}


def test_generate_routes_to_adapter_and_returns_structured_result(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "blue bird", "output_path": str(tmp_path / "bird.png"),
    })
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    interpreter = FakeInterpreter([intent])
    generated = type("Generated", (), {
        "path": tmp_path / "bird.png", "model_id": "SD-Turbo", "width": 256,
        "height": 256, "format": "PNG", "mode": "RGB", "file_size_bytes": 1234,
    })()
    adapter = FakeAdapter(generated)

    from image_agent.config import AppConfig

    app = ImageApplication(
        client=client, config=AppConfig(output_dir=str(tmp_path)),
        interpreter=interpreter, generation_adapter=adapter,
    )
    result = app.run("Wygeneruj niebieskiego ptaka")

    assert result.operation == "generate"
    assert result.status == "completed"
    assert result.model_id == "SD-Turbo"
    assert result.output_path == str(tmp_path / "bird.png")
    assert result.details["width"] == 256
    assert adapter.calls[0][1].id == "SD-Turbo"


def test_dry_run_reports_default_output_path_without_executing(tmp_path):
    from image_agent.config import AppConfig

    output_dir = tmp_path / "lemonade"
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    interpreter = FakeInterpreter([intent])
    adapter = FakeAdapter(None)

    app = ImageApplication(
        client=client,
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=interpreter,
        generation_adapter=adapter,
    )
    result = app.run("Wygeneruj niebieskiego ptaka", dry_run=True)

    assert result.status == "dry_run"
    assert result.adapter_id == "lemonade.generate"
    assert result.model_id == "SD-Turbo"
    assert result.output_path == str(output_dir / "generated.png")
    assert result.missing_fields == []
    assert adapter.calls == []
    assert not output_dir.exists()


def test_refreshes_model_catalog_for_each_request():
    intents = [
        ImageIntent.from_mapping({"operation": "generate", "prompt": "one", "output_path": "/tmp/one.png"}),
        ImageIntent.from_mapping({"operation": "generate", "prompt": "two", "output_path": "/tmp/two.png"}),
    ]
    client = FakeClient([
        payload(model("first", ["image"])),
        payload(model("second", ["image"])),
    ])
    interpreter = FakeInterpreter(intents)
    adapter = FakeAdapter(type("Result", (), {
        "path": Path("/tmp/out.png"), "model_id": "unused", "width": 1,
        "height": 1, "format": "PNG", "mode": "RGB", "file_size_bytes": 10,
    })())
    from image_agent.config import AppConfig

    app = ImageApplication(
        client=client, config=AppConfig(output_dir="/tmp"),
        interpreter=interpreter, generation_adapter=adapter,
    )

    app.run("one")
    app.run("two")

    assert client.calls == 2
    assert [call[1].id for call in adapter.calls] == ["first", "second"]


def test_local_resize_executes_without_model_and_reports_actual_dimensions(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output = tmp_path / "resized.png"
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(output),
        "width": 13, "height": 7,
    })
    client = FakeClient([payload()])
    app = ImageApplication(client=client, interpreter=FakeInterpreter([intent]))

    result = app.run(f"Zmień rozmiar {source} na 13x7 i zapisz {output}")

    assert result.adapter_id == "local.resize"
    assert result.output_path == str(output)
    assert (result.details["width"], result.details["height"]) == (13, 7)


def test_inspect_is_read_only_and_returns_metadata(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGBA", (7, 5), (0, 0, 0, 0)).save(source)
    intent = ImageIntent.from_mapping({"operation": "inspect", "input_path": str(source)})
    app = ImageApplication(client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]))

    result = app.run(f"Sprawdź obraz {source}")

    assert result.output_path is None
    assert result.details["width"] == 7
    assert result.details["height"] == 5
    assert result.details["mode"] == "RGBA"


def test_missing_execution_parameters_fail_before_adapter_call(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "resize", "input_path": str(tmp_path / "in.png")})
    adapter = FakeAdapter(None)
    app = ImageApplication(
        client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]),
        image_processor=type("NeverRun", (), {"resize": lambda *args: pytest.fail("processor must not run")})(),
    )

    with pytest.raises(MissingParametersError, match="width, height"):
        app.run("Zmień rozmiar")
    assert adapter.calls == []


def test_compression_executes_and_reports_met_limit(tmp_path):
    source = tmp_path / "in.png"
    Image.new("RGBA", (20, 20), (20, 80, 140, 0)).save(source)
    output = tmp_path / "out.png"
    intent = ImageIntent.from_mapping({
        "operation": "compress", "input_path": str(source),
        "output_path": str(output), "max_bytes": 100_000,
    })
    result = ImageApplication(
        client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]),
    ).run(f"Skompresuj {source} i zapisz {output}")

    assert result.status == "completed"
    assert result.details["limit_met"] is True
    assert result.output_path == str(output)


def test_upscale_routes_to_upscale_adapter(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "upscale", "input_path": str(tmp_path / "source.png"),
        "output_path": str(tmp_path / "upscaled.png"),
    })
    client = FakeClient([payload(model("RealESRGAN-x4plus", ["upscaling", "image"]))])
    interpreter = FakeInterpreter([intent])
    upscaled = type("Upscaled", (), {
        "path": tmp_path / "upscaled.png", "model_id": "RealESRGAN-x4plus", "width": 64,
        "height": 64, "format": "PNG", "mode": "RGB", "file_size_bytes": 2048,
    })()
    adapter = FakeAdapter(upscaled)

    from image_agent.config import AppConfig

    result = ImageApplication(
        client=client, config=AppConfig(output_dir=str(tmp_path)),
        interpreter=interpreter, upscale_adapter=adapter,
    ).run("Wykonaj upscale")

    assert result.adapter_id == "lemonade.upscale"
    assert result.model_id == "RealESRGAN-x4plus"
    assert adapter.calls[0][1].id == "RealESRGAN-x4plus"


def test_local_convert_uses_requested_format(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output = tmp_path / "converted.jpg"
    intent = ImageIntent.from_mapping({
        "operation": "convert", "input_path": str(source), "output_path": str(output),
        "format": "JPEG",
    })
    app = ImageApplication(client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]))

    result = app.run(f"Konwertuj {source} do JPEG i zapisz {output}")

    assert result.adapter_id == "local.convert"
    assert result.details["format"] == "JPEG"
    assert output.exists()


def test_local_palette_reduction_uses_requested_color_count(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (12, 10), (90, 120, 180)).save(source)
    output = tmp_path / "palette.png"
    intent = ImageIntent.from_mapping({
        "operation": "palette", "input_path": str(source), "output_path": str(output),
        "colors": 4,
    })
    app = ImageApplication(client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]))

    result = app.run(f"Ogranicz {source} do 4 kolorów i zapisz {output}")

    assert result.adapter_id == "local.palette"
    assert result.details["format"] == "PNG"
    with Image.open(output) as image:
        assert len(image.convert("RGB").getcolors(maxcolors=100)) <= 4


def test_compression_dry_run_reports_ready_local_route(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "compress", "input_path": str(tmp_path / "in.png"),
        "output_path": str(tmp_path / "out.png"), "max_bytes": 1000,
    })
    result = ImageApplication(
        client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]),
    ).run("Skompresuj obraz", dry_run=True)

    assert result.status == "dry_run"
    assert "compression_policy" not in result.missing_fields


def test_compression_keeps_best_result_and_reports_unmet_limit(tmp_path):
    source = tmp_path / "large.png"
    Image.effect_noise((256, 256), 100).convert("RGB").save(source)
    output = tmp_path / "compressed.png"
    intent = ImageIntent.from_mapping({
        "operation": "compress", "input_path": str(source),
        "output_path": str(output), "max_bytes": 1,
    })

    result = ImageApplication(
        client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]),
    ).run(f"Skompresuj {source} do 1 bajta i zapisz {output}")

    assert result.status == "limit_not_met"
    assert result.output_path == str(output)
    assert result.details["limit_met"] is False
    assert result.details["file_size_bytes"] == output.stat().st_size
    assert output.exists()


def test_compression_dry_run_no_longer_reports_unresolved_policy(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "compress", "input_path": str(tmp_path / "in.png"),
        "output_path": str(tmp_path / "out.png"), "max_bytes": 1000,
    })
    result = ImageApplication(
        client=FakeClient([payload()]), interpreter=FakeInterpreter([intent]),
    ).run("Skompresuj obraz", dry_run=True)

    assert result.status == "dry_run"
    assert "compression_policy" not in result.missing_fields


def test_generate_uses_default_output_directory_when_path_is_not_specified(tmp_path):
    from image_agent.config import AppConfig

    output_dir = tmp_path / "lemonade"
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    interpreter = FakeInterpreter([intent])
    app = ImageApplication(
        client=client,
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=interpreter,
        generation_adapter=FakeAdapter(None),
    )

    result = app.run("Wygeneruj niebieskiego ptaka", dry_run=True)

    assert result.output_path == str(output_dir / "generated.png")
    assert result.missing_fields == []
    assert not output_dir.exists()


def test_run_uses_task_temporary_directory_for_implicit_output(tmp_path):
    from image_agent.config import AppConfig

    temporary_dir = tmp_path / "image-agent-task-123"
    output_dir = tmp_path / "lemonade"
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    interpreter = FakeInterpreter([intent])
    app = ImageApplication(
        client=client,
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=interpreter,
        generation_adapter=FakeAdapter(None),
    )

    result = app.run(
        "Wygeneruj niebieskiego ptaka",
        dry_run=True,
        temporary_output_dir=str(temporary_dir),
    )

    assert result.output_path == str(temporary_dir / "generated.png")
    assert not temporary_dir.exists()
    assert not output_dir.exists()


def test_temporary_output_mode_redirects_interpreter_output_path(tmp_path):
    from image_agent.config import AppConfig

    temporary_dir = tmp_path / "image-agent-task-123"
    output_dir = tmp_path / "lemonade"
    requested_path = output_dir / "out.png"
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "blue bird",
        "output_path": str(requested_path),
    })
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    interpreter = FakeInterpreter([intent])
    app = ImageApplication(
        client=client,
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=interpreter,
        generation_adapter=FakeAdapter(None),
    )

    result = app.run(
        f"Wygeneruj niebieskiego ptaka i zapisz {requested_path}",
        dry_run=True,
        temporary_output_dir=str(temporary_dir),
    )

    assert result.output_path == str(temporary_dir / "generated.png")
    assert not output_dir.exists()


@pytest.mark.parametrize(
    ("operation", "parameters", "expected_name"),
    [
        ("resize", {"width": 13, "height": 7}, "source-resized-13x7.png"),
        ("convert", {"format": "WEBP"}, "source-converted.webp"),
        ("palette", {"colors": 4}, "source-4-colors.png"),
    ],
)
def test_temporary_output_keeps_local_processing_artifacts_out_of_output_dir(
    tmp_path, operation, parameters, expected_name
):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output_dir = tmp_path / "lemonade"
    temporary_dir = tmp_path / "image-agent-task-123"
    requested_path = output_dir / "intermediate.png"
    intent = ImageIntent.from_mapping({
        "operation": operation,
        "input_path": str(source),
        "output_path": str(requested_path),
        **parameters,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run(
        f"Wykonaj {operation} {source} i zapisz {requested_path}",
        copy_explicit_output=False,
        temporary_output_dir=str(temporary_dir),
    )

    assert result.output_path == str(temporary_dir / expected_name)
    assert Path(result.output_path).is_file()
    assert not output_dir.exists()


def test_local_resize_uses_non_overwriting_default_output_path(tmp_path):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output_dir = tmp_path / "lemonade"
    output_dir.mkdir()
    (output_dir / "source-resized-13x7.png").write_bytes(b"keep-existing")
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "width": 13, "height": 7,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run(f"Zmień rozmiar {source} na 13x7")

    assert result.output_path == str(output_dir / "source-resized-13x7-2.png")
    assert (output_dir / "source-resized-13x7.png").read_bytes() == b"keep-existing"
    assert Image.open(result.output_path).size == (13, 7)


def test_generation_returns_needs_selection_for_multiple_available_models():
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload(
        model("SD-Turbo", ["image"]), model("SDXL-Turbo", ["image"]),
    )])
    app = ImageApplication(client=client, interpreter=FakeInterpreter([intent]))

    result = app.run("Wygeneruj niebieskiego ptaka")

    assert result.status == "needs_selection"
    assert result.available_models == ["SD-Turbo", "SDXL-Turbo"]
    assert result.model_id is None


def test_cli_overrides_are_applied_to_generation_intent(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload({
        "id": "SDXL-Turbo", "labels": ["image"], "downloaded": True,
        "recipe_options": {"width": 512, "height": 512, "steps": 4, "seed": 0},
    })])
    interpreter = FakeInterpreter([intent])
    adapter = FakeAdapter(None)
    app = ImageApplication(client=client, interpreter=interpreter, generation_adapter=adapter)

    result = app.run("Wygeneruj ptaka", dry_run=True, overrides={
        "model_id": "SDXL-Turbo", "width": 768, "height": 512,
        "steps": 4, "seed": 123, "output_path": str(tmp_path / "bird.png"),
    })

    assert result.status == "dry_run"
    routed_intent = result.details["intent"]
    assert routed_intent["model_id"] == "SDXL-Turbo"
    assert routed_intent["width"] == 768
    assert routed_intent["height"] == 512
    assert routed_intent["steps"] == 4
    assert routed_intent["seed"] == 123
    assert routed_intent["output_path"] == str(tmp_path / "bird.png")


def test_dry_run_rejects_generation_option_not_supported_by_selected_model():
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "blue bird", "seed": 42,
    })
    client = FakeClient([payload(model("SD-Turbo", ["image"]))])
    app = ImageApplication(client=client, interpreter=FakeInterpreter([intent]))

    with pytest.raises(ValueError, match="seed.*not declared"):
        app.run("Wygeneruj ptaka", dry_run=True)


def test_completed_generation_reports_parameters_sent_to_model(tmp_path):
    intent = ImageIntent.from_mapping({
        "operation": "generate", "prompt": "blue bird", "output_path": str(tmp_path / "bird.png"),
        "width": 512, "height": 512, "steps": 4,
    })
    client = FakeClient([payload({
        "id": "SDXL-Turbo", "labels": ["image"], "downloaded": True,
        "recipe_options": {"width": 512, "height": 512, "steps": 4},
    })])
    generated = type("Generated", (), {
        "path": tmp_path / "bird.png", "model_id": "SDXL-Turbo", "width": 512,
        "height": 512, "format": "PNG", "mode": "RGB", "file_size_bytes": 1234,
    })()
    from image_agent.config import AppConfig

    result = ImageApplication(
        client=client, config=AppConfig(output_dir=str(tmp_path)),
        interpreter=FakeInterpreter([intent]), generation_adapter=FakeAdapter(generated),
    ).run("Wygeneruj niebieskiego ptaka")

    assert result.details["generation_parameters"] == {
        "width": 512, "height": 512, "steps": 4,
    }


def test_generation_models_exposes_only_downloaded_image_generation_models():
    client = FakeClient([payload(
        {**model("SD-Turbo", ["image"]), "recipe_options": {"width": 512}},
        {**model("RealESRGAN", ["image", "upscaling"])},
        {**model("NotDownloaded", ["image"]), "downloaded": False},
        model("TextModel", ["text"]),
    )])
    app = ImageApplication(client=client, interpreter=FakeInterpreter([]))

    models = app.generation_models()

    assert [item.id for item in models] == ["SD-Turbo"]
    assert models[0].recipe_options == {"width": 512}
    assert client.calls == 1


def test_explicit_output_outside_default_directory_gets_an_additional_copy(tmp_path):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    custom_output = tmp_path / "custom" / "resized.png"
    output_dir = tmp_path / "lemonade"
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(custom_output),
        "width": 13, "height": 7,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run(f"Zmień rozmiar {source} na 13x7 i zapisz {custom_output}")

    additional_copy = output_dir / "resized.png"
    assert result.output_path == str(custom_output)
    assert result.details["additional_output_path"] == str(additional_copy)
    assert custom_output.read_bytes() == additional_copy.read_bytes()
    assert Image.open(additional_copy).size == (13, 7)


def test_explicit_output_copy_uses_suffix_when_default_name_exists(tmp_path):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    custom_output = tmp_path / "custom" / "resized.png"
    output_dir = tmp_path / "lemonade"
    output_dir.mkdir()
    (output_dir / "resized.png").write_bytes(b"keep-existing")
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(custom_output),
        "width": 13, "height": 7,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run(f"Zmień rozmiar {source} na 13x7 i zapisz {custom_output}")

    additional_copy = output_dir / "resized-2.png"
    assert result.details["additional_output_path"] == str(additional_copy)
    assert additional_copy.read_bytes() == custom_output.read_bytes()
    assert (output_dir / "resized.png").read_bytes() == b"keep-existing"


def test_explicit_output_inside_default_directory_is_not_duplicated(tmp_path):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output_dir = tmp_path / "lemonade"
    custom_output = output_dir / "resized.png"
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(custom_output),
        "width": 13, "height": 7,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run(f"Zmień rozmiar {source} na 13x7 i zapisz {custom_output}")

    assert result.output_path == str(custom_output)
    assert "additional_output_path" not in result.details
    assert sorted(path.name for path in output_dir.iterdir()) == ["resized.png"]


def test_dry_run_does_not_create_additional_output_copy(tmp_path):
    from image_agent.config import AppConfig

    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    custom_output = tmp_path / "custom" / "resized.png"
    output_dir = tmp_path / "lemonade"
    intent = ImageIntent.from_mapping({
        "operation": "resize", "input_path": str(source), "output_path": str(custom_output),
        "width": 13, "height": 7,
    })
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=AppConfig(output_dir=str(output_dir)),
        interpreter=FakeInterpreter([intent]),
    )

    result = app.run("dry run", dry_run=True)

    assert result.status == "dry_run"
    assert not output_dir.exists()
    assert not custom_output.parent.exists()


def test_execute_intent_runs_local_convert_without_calling_interpreter(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    output = tmp_path / "converted.jpg"
    app = ImageApplication(
        client=FakeClient([payload()]),
        interpreter=FakeInterpreter([]),
    )
    intent = ImageIntent.from_mapping({
        "operation": "convert",
        "input_path": str(source),
        "output_path": str(output),
        "format": "JPEG",
    })

    result = app.execute_intent(intent)

    assert result.operation == "convert"
    assert result.status == "completed"
    assert result.output_path == str(output)
    assert result.details["format"] == "JPEG"
    assert output.exists()


def test_execute_intent_can_keep_explicit_output_in_private_staging(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (10, 20, 30)).save(source)
    staging = tmp_path / "private-staging" / "converted.jpg"
    output_dir = tmp_path / "configured-output"
    app = ImageApplication(
        client=FakeClient([payload()]),
        config=__import__("image_agent.config", fromlist=["AppConfig"]).AppConfig(
            output_dir=str(output_dir)
        ),
        interpreter=FakeInterpreter([]),
    )
    intent = ImageIntent.from_mapping({
        "operation": "convert",
        "input_path": str(source),
        "output_path": str(staging),
        "format": "JPEG",
    })

    result = app.execute_intent(intent, copy_explicit_output=False)

    assert result.output_path == str(staging)
    assert staging.is_file()
    assert not output_dir.exists()


def test_run_uses_explicit_interpreter_model_for_this_request(tmp_path):
    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "blue bird"})
    client = FakeClient([payload(
        model("SD-Turbo", ["image"]),
        model("Qwen3-4B", ["chat"]),
    )])
    interpreter = FakeInterpreter([intent])
    app = ImageApplication(client=client, interpreter=interpreter)

    result = app.run(
        "Wygeneruj niebieskiego ptaka",
        dry_run=True,
        interpreter_model_id="Qwen3-4B",
        overrides={"model_id": "SD-Turbo", "output_path": str(tmp_path / "bird.png")},
    )

    assert result.status == "dry_run"
    assert interpreter.model_ids == ["Qwen3-4B"]
    assert not hasattr(interpreter, "model_id")


def test_upscale_models_exposes_only_downloaded_upscaling_models():
    client = FakeClient([payload(
        model("RealESRGAN-x4plus", ["image", "upscaling"]),
        {**model("NotDownloaded", ["upscaling"]), "downloaded": False},
        model("SD-Turbo", ["image"]),
    )])
    app = ImageApplication(client=client, interpreter=FakeInterpreter([]))

    models = app.upscale_models()

    assert [item.id for item in models] == ["RealESRGAN-x4plus"]
    assert client.calls == 1


def test_generate_from_prompt_uses_compact_translation_and_selected_models(tmp_path):
    from image_agent.config import AppConfig

    class GenerationInterpreter:
        model_id = "default-llm"

        def __init__(self):
            self.calls = []

        def translate_generation_prompt(self, text, *, image_model_id=None):
            self.calls.append((text, self.model_id, image_model_id))
            return "A red tram in the rain"

    client = FakeClient([payload(
        {"id": "SD-Turbo", "labels": ["image"], "downloaded": True,
         "recipe_options": {"steps": 4, "cfg_scale": 1.0}},
        model("Qwen2.5-1.5B-Instruct-GGUF-Q6_K", ["chat"]),
    )])
    interpreter = GenerationInterpreter()
    generated = type("Generated", (), {
        "path": tmp_path / "tram.png", "model_id": "SD-Turbo", "width": 512,
        "height": 512, "format": "PNG", "mode": "RGB", "file_size_bytes": 1234,
    })()
    adapter = FakeAdapter(generated)
    app = ImageApplication(
        client=client, config=AppConfig(output_dir=str(tmp_path)),
        interpreter=interpreter, generation_adapter=adapter,
    )

    result = app.generate_from_prompt(
        "Czerwony tramwaj w deszczu", model_id="SD-Turbo",
        interpreter_model_id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
        steps=4, cfg_scale=1.0, output_path=str(tmp_path / "tram.png"),
    )

    assert result.status == "completed"
    assert interpreter.calls == [("Czerwony tramwaj w deszczu", "Qwen2.5-1.5B-Instruct-GGUF-Q6_K", "SD-Turbo")]
    assert interpreter.model_id == "default-llm"
    intent, selected_model = adapter.calls[0]
    assert intent.prompt == "A red tram in the rain"
    assert intent.model_id == "SD-Turbo"
    assert intent.steps == 4
    assert intent.cfg_scale == 1.0
    assert selected_model.id == "SD-Turbo"
