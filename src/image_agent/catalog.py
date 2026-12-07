from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .models import ModelInfo


@dataclass(frozen=True, slots=True)
class ModelCatalog:
    models: tuple[ModelInfo, ...]

    @classmethod
    def from_api_payload(cls, payload: Mapping[str, Any]) -> ModelCatalog:
        if not isinstance(payload, Mapping):
            raise TypeError("Lemonade model response must be an object")
        records = payload.get("data")
        if not isinstance(records, list):
            raise TypeError("Lemonade model response field 'data' must be a list")

        parsed: list[ModelInfo] = []
        for index, record in enumerate(records):
            if not isinstance(record, Mapping):
                raise TypeError(f"Model record at index {index} must be an object")
            model_id = record.get("id")
            if not isinstance(model_id, str) or not model_id.strip():
                raise ValueError(f"Model record at index {index} has no valid id")

            labels_value = record.get("labels", [])
            if not isinstance(labels_value, list) or any(
                not isinstance(label, str) or not label for label in labels_value
            ):
                raise TypeError(f"Model {model_id!r} labels must be a list of strings")

            downloaded = record.get("downloaded", False)
            if not isinstance(downloaded, bool):
                raise TypeError(f"Model {model_id!r} downloaded must be a boolean")

            recipe = record.get("recipe")
            if recipe is not None and not isinstance(recipe, str):
                raise TypeError(f"Model {model_id!r} recipe must be a string or None")

            recipe_options = record.get("recipe_options", {})
            if not isinstance(recipe_options, Mapping):
                raise TypeError(f"Model {model_id!r} recipe_options must be an object")
            checkpoints = record.get("checkpoints", {})
            if checkpoints is None:
                checkpoints = {}
            if not isinstance(checkpoints, Mapping):
                raise TypeError(f"Model {model_id!r} checkpoints must be an object")

            parsed.append(ModelInfo(
                id=model_id,
                labels=tuple(labels_value),
                recipe=recipe,
                downloaded=downloaded,
                recipe_options=dict(recipe_options),
                checkpoints=dict(checkpoints),
                raw=dict(record),
            ))
        return cls(models=tuple(parsed))

    def models_for(self, capability: str) -> tuple[ModelInfo, ...]:
        if not isinstance(capability, str) or not capability:
            raise ValueError("Capability must be a non-empty string")
        return tuple(
            model for model in self.models
            if model.downloaded and capability in model.labels
        )

    def by_id(self, model_id: str) -> ModelInfo | None:
        return next((model for model in self.models if model.id == model_id), None)



def chat_models(catalog: ModelCatalog) -> tuple[ModelInfo, ...]:
    """Return downloaded models explicitly marked as chat-capable by Lemonade."""
    return tuple(
        model for model in catalog.models
        if model.downloaded and "chat" in model.labels
    )


def resolve_chat_model(catalog: ModelCatalog, requested_name: str) -> str:
    """Resolve a human-friendly model name to one unambiguous Lemonade model ID."""
    if not isinstance(requested_name, str) or not requested_name.strip():
        raise ValueError("Interpreter model name cannot be empty")
    requested = requested_name.strip().casefold()
    candidates = chat_models(catalog)
    exact = [
        model for model in candidates
        if model.id.casefold() == requested
        or any(
            isinstance(model.raw.get(key), str)
            and model.raw[key].strip().casefold() == requested
            for key in ("name", "display_name", "title")
        )
    ]
    if len(exact) == 1:
        return exact[0].id
    if len(exact) > 1:
        matches = ", ".join(model.id for model in exact)
        raise ValueError(f"Interpreter model name {requested_name!r} is ambiguous: {matches}")

    prefixes = [model for model in candidates if model.id.casefold().startswith(requested)]
    if len(prefixes) == 1:
        return prefixes[0].id
    if len(prefixes) > 1:
        matches = ", ".join(model.id for model in prefixes)
        raise ValueError(f"Interpreter model name {requested_name!r} is ambiguous: {matches}")

    available = ", ".join(model.id for model in candidates) or "none"
    raise ValueError(
        f"No downloaded chat-capable Lemonade model matches {requested_name!r}. "
        f"Available chat models: {available}"
    )
