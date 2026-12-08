from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from urllib.parse import urlsplit

_DEFAULT_LEMONADE_URL = "http://127.0.0.1:13305"
_DEFAULT_INTERPRETER_MODEL = "Qwen2.5-1.5B-Instruct-GGUF-Q6_K"
_DEFAULT_CONNECT_TIMEOUT = 5.0
_DEFAULT_READ_TIMEOUT = 120.0


def default_config_path() -> Path:
    return Path.home() / ".config" / "image-agent" / "configure"


def _default_pictures_dir() -> Path:
    """Resolve the localized XDG pictures directory without evaluating shell code."""
    home = Path.home()
    user_dirs_file = home / ".config" / "user-dirs.dirs"
    try:
        lines = user_dirs_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []

    pattern = re.compile(
        r'''^\s*XDG_PICTURES_DIR\s*=\s*(?:"([^"]*)"|'([^']*)'|([^#\s]+))\s*(?:#.*)?$'''
    )
    for line in lines:
        match = pattern.match(line)
        if match is None:
            continue
        configured = next(value for value in match.groups() if value is not None)
        configured = configured.replace("${HOME}", str(home)).replace("$HOME", str(home))
        pictures_dir = Path(configured).expanduser()
        if pictures_dir.is_absolute():
            return pictures_dir

    localized_pictures = home / "Obrazy"
    return localized_pictures if localized_pictures.is_dir() else home / "Pictures"


def _default_output_dir() -> str:
    return str(_default_pictures_dir() / "lemonade")


@dataclass(frozen=True, slots=True)
class AppConfig:
    lemonade_base_url: str = _DEFAULT_LEMONADE_URL
    interpreter_model: str = _DEFAULT_INTERPRETER_MODEL
    connect_timeout: float = _DEFAULT_CONNECT_TIMEOUT
    read_timeout: float = _DEFAULT_READ_TIMEOUT
    output_dir: str = field(default_factory=_default_output_dir)

    @classmethod
    def from_env(cls, *, interpreter_model: str | None = None) -> AppConfig:
        base_url = os.getenv("IMAGE_AGENT_LEMONADE_URL", _DEFAULT_LEMONADE_URL).rstrip("/")
        output_dir = os.getenv("IMAGE_AGENT_OUTPUT_DIR", _default_output_dir()).strip()
        connect_timeout = _positive_float("IMAGE_AGENT_CONNECT_TIMEOUT", _DEFAULT_CONNECT_TIMEOUT)
        read_timeout = _positive_float("IMAGE_AGENT_READ_TIMEOUT", _DEFAULT_READ_TIMEOUT)

        configured_model = _read_interpreter_model(default_config_path())
        model = interpreter_model if interpreter_model is not None else configured_model

        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("IMAGE_AGENT_LEMONADE_URL must be an absolute HTTP(S) URL")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("interpreter.model must be a non-empty Lemonade model name or ID")
        if not output_dir:
            raise ValueError("IMAGE_AGENT_OUTPUT_DIR cannot be empty")
        return cls(
            lemonade_base_url=base_url,
            interpreter_model=model.strip(),
            output_dir=output_dir,
            connect_timeout=connect_timeout,
            read_timeout=read_timeout,
        )


def _read_interpreter_model(path: Path) -> str:
    if not path.exists():
        return _DEFAULT_INTERPRETER_MODEL
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Cannot read image-agent config {path}: {exc}") from exc
    interpreter = data.get("interpreter", {})
    if not isinstance(interpreter, dict):
        raise TypeError("Configuration section [interpreter] must be a table")
    model = interpreter.get("model", _DEFAULT_INTERPRETER_MODEL)
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Configuration key interpreter.model must be a non-empty string")
    return model.strip()


def _positive_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive number") from exc
    if not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return value
