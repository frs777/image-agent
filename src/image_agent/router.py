from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from .catalog import ModelCatalog
from .intent import ImageOperation
from .models import ModelInfo


class ModelCapabilityError(ValueError):
    """Raised when no downloaded model has the required, explicit capability."""


class ModelSelectionRequired(ModelCapabilityError):
    def __init__(self, model_ids: tuple[str, ...]) -> None:
        self.model_ids = model_ids
        super().__init__("Choose an image model explicitly: " + ", ".join(model_ids))


@dataclass(frozen=True, slots=True)
class Route:
    adapter_id: str
    model: ModelInfo | None = None


class CapabilityRouter:
    _MODEL_ROUTES: ClassVar[dict[ImageOperation, tuple[str, str]]] = {
        ImageOperation.GENERATE: ("image", "lemonade.generate"),
        ImageOperation.UPSCALE: ("upscaling", "lemonade.upscale"),
    }
    _LOCAL_ROUTES: ClassVar[dict[ImageOperation, str]] = {
        ImageOperation.RESIZE: "local.resize",
        ImageOperation.CONVERT: "local.convert",
        ImageOperation.PALETTE: "local.palette",
        ImageOperation.COMPRESS: "local.compress",
        ImageOperation.INSPECT: "local.inspect",
    }

    def select(
        self,
        operation: ImageOperation,
        catalog: ModelCatalog,
        requested_model: str | None = None,
    ) -> Route:
        try:
            operation = ImageOperation(operation)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unsupported image operation: {operation!r}") from exc

        if operation in self._LOCAL_ROUTES:
            if requested_model is not None:
                raise ModelCapabilityError(
                    f"Operation {operation.value!r} is local and does not accept a Lemonade model"
                )
            return Route(adapter_id=self._LOCAL_ROUTES[operation])

        capability, adapter_id = self._MODEL_ROUTES[operation]
        if requested_model is not None:
            model = catalog.by_id(requested_model)
            if (
                model is None
                or not model.downloaded
                or not _supports_operation(model, operation, capability)
            ):
                raise ModelCapabilityError(
                    f"Model {requested_model!r} is unavailable for {operation.value}; "
                    f"a downloaded model with label {capability!r} is required"
                )
            return Route(adapter_id=adapter_id, model=model)

        candidates = tuple(
            model
            for model in catalog.models_for(capability)
            if _supports_operation(model, operation, capability)
        )
        if not candidates:
            raise ModelCapabilityError(
                f"No downloaded model supports {operation.value}; required label: {capability}"
            )
        if len(candidates) > 1:
            sizes = [(model, model.raw.get("size")) for model in candidates]
            if all(size is not None for _, size in sizes):
                model = min(sizes, key=lambda pair: pair[1])[0]
                return Route(adapter_id=adapter_id, model=model)
            if operation is ImageOperation.GENERATE:
                raise ModelSelectionRequired(tuple(model.id for model in candidates))
        return Route(adapter_id=adapter_id, model=candidates[0])


def _supports_operation(
    model: ModelInfo, operation: ImageOperation, capability: str
) -> bool:
    return capability in model.labels and (
        operation is not ImageOperation.GENERATE or "upscaling" not in model.labels
    )
