from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from pathlib import PurePosixPath
from typing import Any


@dataclass(frozen=True, slots=True)
class ModelInfo:
    id: str
    labels: tuple[str, ...] = ()
    recipe: str | None = None
    downloaded: bool = False
    recipe_options: Mapping[str, Any] = field(default_factory=dict)
    checkpoints: Mapping[str, Any] = field(default_factory=dict)
    raw: Mapping[str, Any] = field(default_factory=dict)


def native_upscale_factor(model: ModelInfo) -> float | None:
    """Return a fixed native scale only when model metadata identifies it explicitly."""
    explicit = model.raw.get("native_upscale_factor")
    if (
        isinstance(explicit, (int, float))
        and not isinstance(explicit, bool)
        and isfinite(explicit)
        and explicit > 1
    ):
        return float(explicit)

    known_checkpoint_scales = {
        "realesrgan_x4plus.pth": 4.0,
        "realesrgan_x4plus_anime_6b.pth": 4.0,
    }
    checkpoint_values = [
        model.checkpoints.get("main"),
        model.raw.get("checkpoint"),
    ]
    for checkpoint in checkpoint_values:
        if not isinstance(checkpoint, str) or not checkpoint:
            continue
        filename = PurePosixPath(checkpoint.rsplit(":", 1)[-1]).name.casefold()
        if filename in known_checkpoint_scales:
            return known_checkpoint_scales[filename]
    return None
