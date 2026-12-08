from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ImageResult:
    path: Path
    model_id: str
    width: int
    height: int
    format: str
    mode: str
    file_size_bytes: int
