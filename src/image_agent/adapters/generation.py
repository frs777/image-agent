from __future__ import annotations

from typing import Any

from ..image_ops import ImageInspector
from ..intent import ImageIntent, ImageOperation
from ..lemonade import LemonadeClient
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

    def execute(self, intent: ImageIntent, model: ModelInfo) -> ImageResult:
        if intent.operation is not ImageOperation.GENERATE:
            raise ValueError("GenerationAdapter requires a generate intent")
        if not model.downloaded or "image" not in model.labels or "upscaling" in model.labels:
            raise ValueError("Generation requires a downloaded image-generation model")
        output_path = require_output_path(intent.output_path)
        if (intent.width is None) != (intent.height is None):
            raise ValueError("Generation size requires both width and height")

        options = build_generation_options(intent, model)
        response = self._client.generate_image(model.id, intent.prompt or "", options)
        image_bytes = decode_png_response(response)
        if intent.width is not None and intent.height is not None:
            image_bytes = normalize_png_dimensions(image_bytes, intent.width, intent.height)
        return write_image_result(image_bytes, output_path, model, self._writer, self._inspector)


def build_generation_options(intent: ImageIntent, model: ModelInfo) -> dict[str, Any]:
    """Build only options explicitly declared by the selected Lemonade model."""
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

    options: dict[str, Any] = {}
    if intent.width is not None and intent.height is not None:
        options["size"] = f"{intent.width}x{intent.height}"
    for name in ("steps", "cfg_scale", "seed"):
        value = getattr(intent, name)
        if value is not None:
            options[name] = value
    return options
