import pytest

from image_agent.intent import ImageIntent, ImageOperation


@pytest.mark.parametrize("operation", list(ImageOperation))
def test_parses_every_supported_operation(operation):
    values = {"operation": operation.value}
    if operation is ImageOperation.GENERATE:
        values["prompt"] = "Czerwony samochód na śniegu"
    elif operation is not ImageOperation.INSPECT:
        values["input_path"] = "/tmp/source.png"
    else:
        values["input_path"] = "/tmp/source.png"

    intent = ImageIntent.from_mapping(values)

    assert intent.operation is operation
    assert intent.prompt == values.get("prompt")
    assert intent.input_path == values.get("input_path")


def test_preserves_optional_values_and_does_not_invent_defaults():
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": "Minimalistyczna ikona",
        "width": 512,
        "height": 512,
        "seed": 17,
    })

    assert (intent.width, intent.height, intent.seed) == (512, 512, 17)
    assert intent.output_path is None
    assert intent.model_id is None
    assert intent.steps is None
    assert intent.cfg_scale is None


@pytest.mark.parametrize("payload", [
    {},
    {"operation": "paint"},
    {"operation": "generate", "prompt": 123},
    {"operation": "resize", "input_path": "/tmp/a.png", "width": True},
    {"operation": "resize", "input_path": "/tmp/a.png", "height": 10.5},
    {"operation": "generate", "prompt": "x", "seed": False},
    {"operation": "generate", "prompt": "x", "colors": "256"},
])
def test_rejects_unknown_operations_and_invalid_field_types(payload):
    with pytest.raises((TypeError, ValueError)):
        ImageIntent.from_mapping(payload)


def test_requires_prompt_for_generation_and_input_for_image_operations():
    with pytest.raises(ValueError, match="prompt"):
        ImageIntent.from_mapping({"operation": "generate"})
    with pytest.raises(ValueError, match="input_path"):
        ImageIntent.from_mapping({"operation": "upscale"})


def test_rejects_out_of_range_dimensions_and_parameters():
    with pytest.raises(ValueError):
        ImageIntent.from_mapping({"operation": "resize", "input_path": "a.png", "width": 0})
    with pytest.raises(ValueError):
        ImageIntent.from_mapping({"operation": "generate", "prompt": "x", "cfg_scale": -1})
    with pytest.raises(ValueError):
        ImageIntent.from_mapping({"operation": "generate", "prompt": "x", "colors": 1})
