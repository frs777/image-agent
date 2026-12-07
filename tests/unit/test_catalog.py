import pytest

from image_agent.catalog import ModelCatalog


def payload(models):
    return {"object": "list", "data": models}


def model(model_id, labels, downloaded=True, **extra):
    return {
        "id": model_id,
        "labels": labels,
        "recipe": "llamacpp",
        "downloaded": downloaded,
        "recipe_options": {},
        **extra,
    }


def test_parses_multiple_models_and_keeps_source_metadata():
    catalog = ModelCatalog.from_api_payload(payload([
        model("generator-x", ["image"], checkpoints={"main": "x.gguf"}),
        model("upscaler-y", ["upscaling", "image"], recipe="realesrgan"),
    ]))

    assert [item.id for item in catalog.models] == ["generator-x", "upscaler-y"]
    assert catalog.models[0].checkpoints == {"main": "x.gguf"}
    assert catalog.models[1].recipe == "realesrgan"


def test_empty_data_is_a_valid_empty_catalog():
    assert ModelCatalog.from_api_payload(payload([])).models == ()


def test_missing_optional_fields_fail_closed_for_execution():
    catalog = ModelCatalog.from_api_payload(payload([{"id": "unknown-model"}]))

    assert catalog.models[0].labels == ()
    assert catalog.models[0].downloaded is False
    assert catalog.models[0].recipe is None
    assert catalog.models[0].recipe_options == {}
    assert catalog.models_for("image") == ()


@pytest.mark.parametrize("bad_model", [
    {"id": "bad", "labels": "image", "downloaded": True},
    {"id": "bad", "labels": ["image", 7], "downloaded": True},
    {"id": "bad", "labels": [], "downloaded": "true"},
    {"id": "bad", "labels": [], "downloaded": True, "recipe_options": []},
    {"labels": ["image"], "downloaded": True},
])
def test_rejects_malformed_model_records(bad_model):
    with pytest.raises((TypeError, ValueError)):
        ModelCatalog.from_api_payload(payload([bad_model]))


def test_models_for_requires_downloaded_and_exact_capability_label():
    catalog = ModelCatalog.from_api_payload(payload([
        model("downloaded-image", ["image"], True),
        model("remote-image", ["image"], False),
        model("downloaded-upscale", ["upscaling"], True),
        model("name-only-sd", ["chat"], True),
    ]))

    assert [item.id for item in catalog.models_for("image")] == ["downloaded-image"]
    assert [item.id for item in catalog.models_for("upscaling")] == ["downloaded-upscale"]
    assert catalog.models_for("stable-diffusion") == ()


def test_new_catalog_does_not_reuse_previous_model_list():
    first = ModelCatalog.from_api_payload(payload([model("first", ["image"])]))
    second = ModelCatalog.from_api_payload(payload([model("second", ["image"])]))

    assert [item.id for item in first.models] == ["first"]
    assert [item.id for item in second.models] == ["second"]
