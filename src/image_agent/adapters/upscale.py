from __future__ import annotations

from io import BytesIO
from math import isclose
from typing import Any

from PIL import Image

from ..image_ops import ImageInspector
from ..intent import ImageIntent, ImageOperation
from ..lemonade import LemonadeClient
from ..models import ModelInfo, native_upscale_factor
from ..resources import ensure_available_memory, translate_memory_errors
from ..results import ImageResult
from ..storage import OutputWriter
from .common import decode_png_response, require_output_path, write_image_result


class UpscaleAdapter:
    def __init__(
        self,
        client: LemonadeClient,
        writer: OutputWriter | None = None,
        inspector: ImageInspector | None = None,
    ) -> None:
        self._client = client
        self._writer = writer or OutputWriter()
        self._inspector = inspector or ImageInspector()

    @translate_memory_errors("Lemonade upscaling input preparation")
    def execute(self, intent: ImageIntent, model: ModelInfo) -> ImageResult:
        if intent.operation is not ImageOperation.UPSCALE:
            raise ValueError("UpscaleAdapter requires an upscale intent")
        if not model.downloaded or "upscaling" not in model.labels:
            raise ValueError("Upscale requires a downloaded upscaling model")
        output_path = require_output_path(intent.output_path)

        options: dict[str, Any] = {}
        if intent.upscale_factor is not None:
            factor_spec = model.recipe_options.get("upscale_factor")
            if factor_spec is None:
                native_factor = native_upscale_factor(model)
                if native_factor is None:
                    raise ValueError(
                        f"Model {model.id!r} does not declare support for upscale_factor"
                    )
                if not isclose(intent.upscale_factor, native_factor, rel_tol=0.0, abs_tol=1e-9):
                    raise ValueError(
                        f"Model {model.id!r} has a fixed native upscale factor {native_factor:g}x"
                    )
                # Fixed-scale models use their checkpoint's native scale; Lemonade expects no option.
            else:
                if isinstance(factor_spec, dict):
                    minimum = factor_spec.get("minimum")
                    maximum = factor_spec.get("maximum")
                    if minimum is not None and intent.upscale_factor < minimum:
                        raise ValueError(f"upscale_factor is below the model minimum {minimum}")
                    if maximum is not None and intent.upscale_factor > maximum:
                        raise ValueError(f"upscale_factor exceeds the model maximum {maximum}")
                options["upscale_factor"] = intent.upscale_factor

        with Image.open(intent.input_path) as probe:
            required = probe.width * probe.height * 8
        ensure_available_memory(required, "Lemonade upscaling input preparation")
        with Image.open(intent.input_path) as source:
            source.load()
            png_buffer = BytesIO()
            source.save(png_buffer, format="PNG")
        response = self._client.upscale_image(model.id, png_buffer.getvalue(), options)
        image_bytes = decode_png_response(response)
        return write_image_result(image_bytes, output_path, model, self._writer, self._inspector)
