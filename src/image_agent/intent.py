from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Any


class ImageOperation(StrEnum):
    GENERATE = "generate"
    UPSCALE = "upscale"
    RESIZE = "resize"
    CONVERT = "convert"
    PALETTE = "palette"
    COMPRESS = "compress"
    INSPECT = "inspect"


@dataclass(frozen=True, slots=True)
class ImageIntent:
    operation: ImageOperation
    prompt: str | None = None
    input_path: str | None = None
    output_path: str | None = None
    width: int | None = None
    height: int | None = None
    format: str | None = None
    max_bytes: int | None = None
    colors: int | None = None
    model_id: str | None = None
    steps: int | None = None
    cfg_scale: float | None = None
    seed: int | None = None
    upscale_factor: float | None = None

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> ImageIntent:
        if not isinstance(values, Mapping):
            raise TypeError("Image intent must be a mapping")

        allowed = {field for field in cls.__dataclass_fields__}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"Unknown image intent field(s): {', '.join(sorted(unknown))}")
        if "operation" not in values:
            raise ValueError("Missing required field: operation")

        try:
            operation = ImageOperation(values["operation"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unsupported image operation: {values['operation']!r}") from exc

        string_fields = ("prompt", "input_path", "output_path", "format", "model_id")
        for name in string_fields:
            value = values.get(name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise TypeError(f"{name} must be a non-empty string or None")

        integer_fields = ("width", "height", "max_bytes", "colors", "steps", "seed")
        for name in integer_fields:
            value = values.get(name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
                raise TypeError(f"{name} must be an integer or None")

        float_fields = ("cfg_scale", "upscale_factor")
        for name in float_fields:
            value = values.get(name)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise TypeError(f"{name} must be a finite number or None")

        for name in ("width", "height", "max_bytes", "steps"):
            value = values.get(name)
            if value is not None and value <= 0:
                raise ValueError(f"{name} must be greater than zero")
        if values.get("colors") is not None and not 2 <= values["colors"] <= 256:
            raise ValueError("colors must be between 2 and 256")
        if values.get("cfg_scale") is not None and values["cfg_scale"] < 0:
            raise ValueError("cfg_scale cannot be negative")
        if values.get("upscale_factor") is not None and values["upscale_factor"] <= 0:
            raise ValueError("upscale_factor must be greater than zero")

        if operation is ImageOperation.GENERATE:
            if not values.get("prompt", "").strip():
                raise ValueError("generate operation requires prompt")
        elif not values.get("input_path", "").strip():
            raise ValueError(f"{operation.value} operation requires input_path")

        normalized = dict(values)
        normalized["operation"] = operation
        return cls(**normalized)
