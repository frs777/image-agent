from __future__ import annotations

import warnings
from collections.abc import Mapping
from typing import Any

from ..image_ops import ImageInspector
from ..intent import ImageIntent, ImageOperation
from ..lemonade import LemonadeClient, RequestCancellation
from ..models import ModelInfo
from ..results import ImageResult
from ..storage import OutputWriter
from .common import (
    decode_png_response,
    normalize_png_dimensions,
    require_output_path,
    write_image_result,
)


class GenerationAdapter:
    def __init__(
        self,
        client: LemonadeClient,
        writer: OutputWriter | None = None,
        inspector: ImageInspector | None = None,
    ) -> None:
        self._client = client
        self._writer = writer or OutputWriter()
        self._inspector = inspector or ImageInspector()

    def execute(
        self, intent: ImageIntent, model: ModelInfo,
        *, cancellation: RequestCancellation | None = None,
    ) -> ImageResult:
        if intent.operation is not ImageOperation.GENERATE:
            raise ValueError("GenerationAdapter requires a generate intent")
        if not model.downloaded or "image" not in model.labels or "upscaling" in model.labels:
            raise ValueError("Generation requires a downloaded image-generation model")
        output_path = require_output_path(intent.output_path)
        if (intent.width is None) != (intent.height is None):
            raise ValueError("Generation size requires both width and height")

        options = build_generation_options(intent, model)
        for message in generation_advisories(intent, model):
            warnings.warn(message, UserWarning, stacklevel=2)
        if cancellation is not None and model.recipe == "sd-cpp":
            response = self._client.generate_image_async(
                model.id, intent.prompt or "", options, cancellation=cancellation
            )
        elif cancellation is None:
            response = self._client.generate_image(model.id, intent.prompt or "", options)
        else:
            response = self._client.generate_image(
                model.id, intent.prompt or "", options, cancellation=cancellation
            )
        image_bytes = decode_png_response(response)
        if intent.width is not None and intent.height is not None:
            image_bytes = normalize_png_dimensions(image_bytes, intent.width, intent.height)
        return write_image_result(image_bytes, output_path, model, self._writer, self._inspector)


def build_generation_options(intent: ImageIntent, model: ModelInfo) -> dict[str, Any]:
    """Build declared model options plus the required SDXL-Base sampler override."""
    declared = model.recipe_options
    requested = {
        "width": intent.width,
        "height": intent.height,
        "steps": intent.steps,
        "cfg_scale": intent.cfg_scale,
        "seed": intent.seed,
    }
    for name, value in requested.items():
        if value is not None and name not in declared:
            raise ValueError(f"Generation parameter {name!r} is not declared by model {model.id!r}")
    if (intent.width is None) != (intent.height is None):
        raise ValueError("Generation size requires both width and height")
    if intent.width is not None and intent.height is not None:
        _validate_model_image_constraints(intent.width, intent.height, model)

    options: dict[str, Any] = {}
    if intent.width is not None and intent.height is not None:
        options["size"] = f"{intent.width}x{intent.height}"
    for name in ("steps", "cfg_scale", "seed"):
        value = getattr(intent, name)
        if value is not None:
            options[name] = value
    if model.id == "SDXL-Base-1.0":
        options["sample_method"] = "euler_a"
    return options


def _validate_model_image_constraints(width: int, height: int, model: ModelInfo) -> None:
    """Enforce only explicit hard image constraints published by the selected model."""
    constraints = model.raw.get("image_constraints")
    if constraints is None:
        constraints = model.recipe_options.get("image_constraints")
    if constraints is None:
        constraints = {
            name: source[name]
            for source in (model.raw, model.recipe_options)
            for name in ("max_width", "max_height", "max_pixels")
            if name in source
        }
    if not isinstance(constraints, Mapping):
        raise TypeError(f"Model {model.id!r} image_constraints metadata must be an object")

    requested = {"max_width": width, "max_height": height, "max_pixels": width * height}
    for name, actual in requested.items():
        maximum = constraints.get(name)
        if maximum is None:
            continue
        if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum <= 0:
            raise ValueError(
                f"Model {model.id!r} published invalid hard image constraint {name!r}: {maximum!r}"
            )
        if actual > maximum:
            raise ValueError(
                f"Requested image {width}x{height} exceeds model {model.id!r} hard constraint "
                f"{name}={maximum}; select a model with higher limits or request a supported size"
            )


def generation_advisories(intent: ImageIntent, model: ModelInfo) -> list[str]:
    """Describe model soft caps without treating them as hard application limits."""
    if intent.width is None or intent.height is None:
        return []
    soft_cap = model.recipe_options.get("soft_pixel_cap")
    if isinstance(soft_cap, bool) or not isinstance(soft_cap, int) or soft_cap <= 0:
        return []
    requested_pixels = intent.width * intent.height
    if requested_pixels <= soft_cap:
        return []
    warning = (
        f"Requested size {intent.width}x{intent.height} ({requested_pixels} pixels) exceeds "
        f"model {model.id!r} advisory soft_pixel_cap={soft_cap}; the backend may constrain or reject it. "
        "The Image Agent will not silently reduce the requested dimensions."
    )
    return [warning]
