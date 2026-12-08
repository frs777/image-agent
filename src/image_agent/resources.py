from __future__ import annotations

import re
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any, TypeVar

from PIL import Image

# Replace Pillow's fixed decompression-bomb pixel threshold with live resource checks below.
Image.MAX_IMAGE_PIXELS = None


class ImageResourceError(RuntimeError):
    """An image operation could not complete with the resources currently available."""


_F = TypeVar("_F", bound=Callable[..., Any])


def available_memory_bytes(
    proc_root: str | Path = "/proc",
    cgroup_root: str | Path = "/sys/fs/cgroup",
) -> int | None:
    """Return the lowest visible host/container memory headroom, if discoverable."""
    proc = Path(proc_root)
    cgroup = Path(cgroup_root)
    candidates: list[int] = []

    try:
        meminfo = (proc / "meminfo").read_text(encoding="ascii")
        match = re.search(r"^MemAvailable:\s+(\d+)\s+kB\s*$", meminfo, re.MULTILINE)
        if match:
            candidates.append(int(match.group(1)) * 1024)
    except OSError:
        pass

    # cgroup v2: memory.max/current; "max" means no finite cgroup cap.
    try:
        limit_text = (cgroup / "memory.max").read_text(encoding="ascii").strip()
        current_text = (cgroup / "memory.current").read_text(encoding="ascii").strip()
        if limit_text != "max":
            candidates.append(max(0, int(limit_text) - int(current_text)))
    except (OSError, ValueError):
        pass

    # cgroup v1: memory.limit_in_bytes/usage_in_bytes.
    try:
        limit_text = (cgroup / "memory" / "memory.limit_in_bytes").read_text(encoding="ascii").strip()
        current_text = (cgroup / "memory" / "memory.usage_in_bytes").read_text(encoding="ascii").strip()
        limit = int(limit_text)
        current = int(current_text)
        if 0 < limit < (1 << 60):
            candidates.append(max(0, limit - current))
    except (OSError, ValueError):
        pass

    return min(candidates) if candidates else None


def ensure_available_memory(
    required_bytes: int,
    operation: str,
    *,
    available_bytes: int | None = None,
    resource_name: str = "memory",
) -> None:
    """Reject only when a live resource snapshot cannot satisfy a known minimum."""
    if isinstance(required_bytes, bool) or not isinstance(required_bytes, int) or required_bytes < 0:
        raise ValueError("required_bytes must be a non-negative integer")
    available = available_memory_bytes() if available_bytes is None else available_bytes
    if available is not None and (
        isinstance(available, bool) or not isinstance(available, int) or available < 0
    ):
        raise ValueError("available_bytes must be a non-negative integer or None")
    if available is not None and required_bytes > available:
        raise ImageResourceError(
            f"{operation} requires at least {required_bytes / (1024 ** 3):.2f} GiB of {resource_name}, "
            f"but only {available / (1024 ** 3):.2f} GiB is currently available. "
            "No lower resolution was substituted. Free resources, use a larger-memory device, "
            "or use a backend that streams or writes output tiles where supported."
        )


def memory_exhaustion_error(operation: str) -> ImageResourceError:
    available = available_memory_bytes()
    if available is None:
        detail = "available memory could not be determined"
    else:
        detail = f"approximately {available / (1024 ** 3):.2f} GiB of host/container memory was available at failure time"
    return ImageResourceError(
        f"{operation} could not complete because available memory/resources were exhausted; {detail}. "
        "CUDA device headroom may differ from host memory. No lower resolution was substituted. "
        "Retry after freeing resources or use a backend that streams output tiles where supported."
    )


def translate_memory_errors(operation: str) -> Callable[[_F], _F]:
    """Translate Python/PyTorch allocation failures into actionable domain errors."""
    def decorate(function: _F) -> _F:
        @wraps(function)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            try:
                return function(*args, **kwargs)
            except MemoryError as exc:
                raise memory_exhaustion_error(operation) from exc
            except RuntimeError as exc:
                if "out of memory" in str(exc).casefold() or "outofmemoryerror" in type(exc).__name__.casefold():
                    raise memory_exhaustion_error(operation) from exc
                raise
        return wrapped  # type: ignore[return-value]
    return decorate
