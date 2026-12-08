import pytest

from image_agent.catalog import ModelCatalog
from image_agent.intent import ImageOperation
from image_agent.router import CapabilityRouter, ModelCapabilityError


def make_catalog():
    return ModelCatalog.from_api_payload(
        {
            "data": [
                {"id": "gen-a", "labels": ["image"], "downloaded": True},
                {"id": "up-a", "labels": ["upscaling", "image"], "downloaded": True},
                {"id": "not-downloaded", "labels": ["image"], "downloaded": False},
                {"id": "chat-only", "labels": ["chat"], "downloaded": True},
            ]
        }
    )


@pytest.mark.parametrize(
    ("operation", "capability", "adapter"),
    [
        (ImageOperation.GENERATE, "image", "lemonade.generate"),
        (ImageOperation.UPSCALE, "upscaling", "lemonade.upscale"),
    ],
)
def test_routes_model_operations_by_explicit_capability(operation, capability, adapter):
    route = CapabilityRouter().select(operation, make_catalog())

    assert route.model.id == make_catalog().models_for(capability)[0].id
    assert route.adapter_id == adapter


@pytest.mark.parametrize(
    ("operation", "adapter"),
    [
        (ImageOperation.RESIZE, "local.resize"),
        (ImageOperation.CONVERT, "local.convert"),
        (ImageOperation.PALETTE, "local.palette"),
        (ImageOperation.COMPRESS, "local.compress"),
        (ImageOperation.INSPECT, "local.inspect"),
    ],
)
def test_local_operations_do_not_select_a_lemonade_model(operation, adapter):
    route = CapabilityRouter().select(operation, make_catalog())

    assert route.model is None
    assert route.adapter_id == adapter


def test_requested_model_is_used_only_when_downloaded_and_capable():
    route = CapabilityRouter().select(
        ImageOperation.UPSCALE, make_catalog(), requested_model="up-a"
    )

    assert route.model.id == "up-a"


@pytest.mark.parametrize(
    "model_id", ["chat-only", "not-downloaded", "gen-a", "missing"]
)
def test_rejects_requested_model_without_required_capability(model_id):
    with pytest.raises(ModelCapabilityError):
        CapabilityRouter().select(
            ImageOperation.UPSCALE, make_catalog(), requested_model=model_id
        )


def test_fails_clearly_when_no_downloaded_model_supports_operation():
    empty = ModelCatalog.from_api_payload({"data": []})

    with pytest.raises(ModelCapabilityError, match="upscaling"):
        CapabilityRouter().select(ImageOperation.UPSCALE, empty)


def test_generation_skips_models_that_are_classified_as_upscalers():
    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {
                    "id": "upscaler-first",
                    "labels": ["upscaling", "on-demand", "image"],
                    "downloaded": True,
                },
                {"id": "generator-second", "labels": ["image"], "downloaded": True},
            ]
        }
    )

    route = CapabilityRouter().select(ImageOperation.GENERATE, catalog)

    assert route.model.id == "generator-second"


def test_rejects_upscaler_when_explicitly_requested_for_generation():
    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {
                    "id": "realesrgan",
                    "labels": ["upscaling", "image"],
                    "downloaded": True,
                },
            ]
        }
    )

    with pytest.raises(ModelCapabilityError):
        CapabilityRouter().select(
            ImageOperation.GENERATE, catalog, requested_model="realesrgan"
        )


def test_generation_selects_smallest_model_when_multiple_candidates():
    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {
                    "id": "SDXL-Turbo",
                    "labels": ["image"],
                    "downloaded": True,
                    "size": 6.46,
                },
                {
                    "id": "SD-Turbo",
                    "labels": ["image"],
                    "downloaded": True,
                    "size": 4.86,
                },
            ]
        }
    )

    route = CapabilityRouter().select(ImageOperation.GENERATE, catalog)

    assert route.model.id == "SD-Turbo"


def test_router_respects_explicit_model_choice_when_multiple_available():
    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {
                    "id": "SDXL-Turbo",
                    "labels": ["image"],
                    "downloaded": True,
                    "size": 6.46,
                },
                {
                    "id": "SD-Turbo",
                    "labels": ["image"],
                    "downloaded": True,
                    "size": 4.86,
                },
            ]
        }
    )

    route = CapabilityRouter().select(
        ImageOperation.GENERATE, catalog, requested_model="SDXL-Turbo"
    )

    assert route.model.id == "SDXL-Turbo"


def test_router_selects_smallest_for_upscale_when_multiple_available():
    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {
                    "id": "RealESRGAN-x4plus",
                    "labels": ["upscaling", "on-demand", "image"],
                    "downloaded": True,
                    "size": 0.062,
                },
                {
                    "id": "RealESRGAN-x4plus-anime",
                    "labels": ["upscaling", "on-demand", "image"],
                    "downloaded": True,
                    "size": 0.017,
                },
            ]
        }
    )

    route = CapabilityRouter().select(ImageOperation.UPSCALE, catalog)

    assert route.model.id == "RealESRGAN-x4plus-anime"


def test_generation_falls_back_to_explicit_selection_when_size_missing():
    from image_agent.router import ModelSelectionRequired

    catalog = ModelCatalog.from_api_payload(
        {
            "data": [
                {"id": "model-a", "labels": ["image"], "downloaded": True},
                {"id": "model-b", "labels": ["image"], "downloaded": True, "size": 1.0},
            ]
        }
    )

    with pytest.raises(ModelSelectionRequired):
        CapabilityRouter().select(ImageOperation.GENERATE, catalog)
