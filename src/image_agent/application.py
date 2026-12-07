from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping

from .adapters import GenerationAdapter, UpscaleAdapter
from .adapters.generation import build_generation_options
from .adapters.realesrgan_v3 import MODEL_ID as REALESRGAN_V3_MODEL_ID, RealESRGANV3Upscaler
from .catalog import ModelCatalog, chat_models, resolve_chat_model
from .config import AppConfig
from .image_ops import ImageInspector, ImageProcessor
from .intent import ImageIntent, ImageOperation
from .interpreter import IntentInterpreter
from .lemonade import LemonadeClient
from .router import CapabilityRouter, ModelSelectionRequired, Route
from .storage import OutputWriter


class ApplicationError(RuntimeError):
    pass


class MissingParametersError(ApplicationError):
    pass


@dataclass(frozen=True, slots=True)
class ImageTaskResult:
    operation: str
    status: str
    adapter_id: str
    model_id: str | None
    output_path: str | None
    details: dict[str, Any] = field(default_factory=dict)
    missing_fields: list[str] = field(default_factory=list)
    available_models: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation": self.operation,
            "status": self.status,
            "adapter_id": self.adapter_id,
            "model_id": self.model_id,
            "output_path": self.output_path,
            "details": dict(self.details),
            "missing_fields": list(self.missing_fields),
            "available_models": list(self.available_models),
        }


class ImageApplication:
    def __init__(
        self,
        client: LemonadeClient | None = None,
        *,
        config: AppConfig | None = None,
        interpreter: IntentInterpreter | None = None,
        router: CapabilityRouter | None = None,
        generation_adapter: GenerationAdapter | None = None,
        upscale_adapter: UpscaleAdapter | None = None,
        realesrgan_upscaler: RealESRGANV3Upscaler | None = None,
        image_processor: ImageProcessor | None = None,
        inspector: ImageInspector | None = None,
    ) -> None:
        self._config = config or AppConfig.from_env()
        self._client = client or LemonadeClient(self._config)
        self._uses_configured_interpreter = interpreter is None
        self._interpreter = interpreter or IntentInterpreter(
            self._client, model_id=self._config.interpreter_model
        )
        self._router = router or CapabilityRouter()
        self._generation = generation_adapter or GenerationAdapter(self._client)
        self._upscale = upscale_adapter or UpscaleAdapter(self._client)
        self._realesrgan = realesrgan_upscaler or RealESRGANV3Upscaler()
        self._images = image_processor or ImageProcessor()
        self._inspector = inspector or ImageInspector()

    def interpreter_models(self):
        """Return downloaded Lemonade models explicitly marked as chat-capable."""
        catalog = ModelCatalog.from_api_payload(self._client.get_models())
        return chat_models(catalog)

    def generation_models(self):
        """Return currently downloaded models that support image generation."""
        catalog = ModelCatalog.from_api_payload(self._client.get_models())
        return tuple(
            model for model in catalog.models_for("image")
            if "upscaling" not in model.labels
        )

    def validate_processing(
        self,
        *,
        resize_preset: str | None = None,
        output_format: str | None = None,
        denoise_strength: float = 0.5,
    ) -> dict[str, Any]:
        """Validate local Real-ESRGAN v3 assets and requested output format."""
        from .image_ops import _normalize_format, upscale_preset_plan

        plan = upscale_preset_plan(resize_preset) if resize_preset is not None else None
        normalized_format = _normalize_format(output_format) if output_format is not None else None
        if plan is not None:
            self._realesrgan.validate(
                outscales=plan["inference_scales"], denoise_strength=denoise_strength
            )
        return {
            "upscale_plan": plan,
            "upscale_model_id": REALESRGAN_V3_MODEL_ID if plan else None,
            "output_format": normalized_format,
        }

    def process_file(
        self,
        input_path: str,
        *,
        resize_preset: str | None = None,
        resize_dimensions: tuple[int, int] | None = None,
        output_format: str | None = None,
        output_path: str | None = None,
        denoise_strength: float = 0.5,
        dry_run: bool = False,
    ) -> ImageTaskResult:
        """Run local Real-ESRGAN v3 inference and/or convert an existing image."""
        from tempfile import TemporaryDirectory
        from .image_ops import _normalize_format, upscale_preset_plan

        source_info = self._inspector.inspect(input_path)
        if resize_preset is not None and resize_dimensions is not None:
            raise ValueError("Choose either an AI upscale preset or exact resize dimensions")
        plan = upscale_preset_plan(resize_preset) if resize_preset is not None else None
        if plan is not None:
            self._realesrgan.validate(
                outscales=plan["inference_scales"], denoise_strength=denoise_strength
            )
        normalized_format = _normalize_format(output_format) if output_format else source_info.format
        extension = {"JPEG": ".jpg"}.get(normalized_format, "." + normalized_format.lower())
        if output_path is None:
            stem = Path(input_path).stem
            suffix = ("-" + resize_preset if resize_preset else "")
            if resize_dimensions is not None:
                suffix += f"-{resize_dimensions[0]}x{resize_dimensions[1]}"
            suffix += ("-" + normalized_format.lower() if output_format else "")
            directory = Path(self._config.output_dir).expanduser()
            target = directory / f"{stem}{suffix}{extension}"
            index = 2
            while target.exists():
                target = directory / f"{stem}{suffix}-{index}{extension}"
                index += 1
            output_path = str(target)
        if dry_run:
            return ImageTaskResult(
                operation="postprocess",
                status="dry_run",
                adapter_id="local.realesrgan_v3" if plan else "local.postprocess",
                model_id=REALESRGAN_V3_MODEL_ID if plan else None,
                output_path=output_path,
                details={
                    "input_path": input_path,
                    "source_width": source_info.width,
                    "source_height": source_info.height,
                    "source_format": source_info.format,
                    "resize_preset": resize_preset,
                    "resize_dimensions": resize_dimensions,
                    "upscale_plan": plan,
                    "denoise_strength": denoise_strength if plan else None,
                    "output_format": normalized_format,
                },
            )

        current_path = Path(input_path)
        with TemporaryDirectory(prefix="image-agent-realesrgan-") as temporary_dir:
            if plan is not None:
                for index, scale in enumerate(plan["inference_scales"], start=1):
                    intermediate = Path(temporary_dir) / f"pass-{index}.png"
                    current_info = self._inspector.inspect(current_path)
                    self._realesrgan.upscale(
                        current_path,
                        intermediate,
                        outscale=scale,
                        denoise_strength=denoise_strength,
                    )
                    actual = self._inspector.inspect(intermediate)
                    expected = (round(current_info.width * scale), round(current_info.height * scale))
                    if (actual.width, actual.height) != expected:
                        raise ApplicationError(
                            f"Real-ESRGAN v3 returned {actual.width}x{actual.height}; "
                            f"expected {expected[0]}x{expected[1]} for {scale}x inference"
                        )
                    current_path = intermediate

            if resize_dimensions is not None:
                output = self._images.resize(
                    current_path, output_path, resize_dimensions[0], resize_dimensions[1]
                )
            else:
                output = self._images.convert(current_path, output_path, normalized_format)

        info = _info_to_dict(self._inspector.inspect(output))
        info.update({
            "input_path": input_path,
            "resize_preset": resize_preset,
            "resize_dimensions": resize_dimensions,
            "upscale_passes": len(plan["inference_scales"]) if plan else 0,
            "denoise_strength": denoise_strength if plan else None,
        })
        return ImageTaskResult(
            operation="postprocess",
            status="completed",
            adapter_id="local.realesrgan_v3" if plan else "local.postprocess",
            model_id=REALESRGAN_V3_MODEL_ID if plan else None,
            output_path=str(output),
            details=info,
        )

    def run(
        self,
        user_text: str,
        *,
        dry_run: bool = False,
        overrides: Mapping[str, Any] | None = None,
    ) -> ImageTaskResult:
        catalog = ModelCatalog.from_api_payload(self._client.get_models())
        if self._uses_configured_interpreter:
            self._interpreter.model_id = resolve_chat_model(
                catalog, self._config.interpreter_model
            )
        intent = self._interpreter.interpret(user_text, catalog)
        if overrides:
            intent_values = _intent_to_dict(intent)
            unsupported = set(overrides) - {"model_id", "width", "height", "steps", "cfg_scale", "seed", "output_path"}
            if unsupported:
                raise ApplicationError("Unsupported CLI override(s): " + ", ".join(sorted(unsupported)))
            if intent.operation is not ImageOperation.GENERATE and set(overrides) - {"output_path"}:
                raise ApplicationError("--model, --width, --height, --steps, --cfg-scale and --seed apply only to generate")
            intent_values.update({key: value for key, value in overrides.items() if value is not None})
            intent = ImageIntent.from_mapping(intent_values)
        explicit_output_path = intent.output_path is not None
        if intent.output_path is None:
            default_path = _default_output_path(intent, self._config.output_dir)
            if default_path is not None:
                intent = ImageIntent.from_mapping({
                    **_intent_to_dict(intent),
                    "output_path": str(default_path),
                })
        try:
            route = self._router.select(intent.operation, catalog, requested_model=intent.model_id)
        except ModelSelectionRequired as exc:
            return ImageTaskResult(
                operation=intent.operation.value,
                status="needs_selection",
                adapter_id="lemonade.generate",
                model_id=None,
                output_path=intent.output_path,
                details={"intent": _intent_to_dict(intent)},
                available_models=list(exc.model_ids),
            )
        if intent.operation is ImageOperation.GENERATE and route.model is not None:
            build_generation_options(intent, route.model)
        missing = _missing_fields(intent)

        if dry_run:
            return ImageTaskResult(
                operation=intent.operation.value,
                status="dry_run",
                adapter_id=route.adapter_id,
                model_id=route.model.id if route.model else None,
                output_path=intent.output_path,
                details={"intent": _intent_to_dict(intent)},
                missing_fields=missing,
            )

        if missing:
            raise MissingParametersError(
                "Missing required parameter(s): " + ", ".join(missing)
            )
        if intent.operation is ImageOperation.GENERATE:
            result = self._generation.execute(intent, _require_model(route))
            return self._copy_explicit_output(
                _result_from_image(intent, route, result), explicit_output_path=explicit_output_path
            )
        if intent.operation is ImageOperation.UPSCALE:
            result = self._upscale.execute(intent, _require_model(route))
            return self._copy_explicit_output(
                _result_from_image(intent, route, result), explicit_output_path=explicit_output_path
            )
        if intent.operation is ImageOperation.RESIZE:
            output = self._images.resize(
                intent.input_path, intent.output_path, intent.width, intent.height
            )
            return self._copy_explicit_output(
                _result_from_path(intent.operation, route, output, self._inspector),
                explicit_output_path=explicit_output_path,
            )
        if intent.operation is ImageOperation.CONVERT:
            output = self._images.convert(intent.input_path, intent.output_path, intent.format)
            return self._copy_explicit_output(
                _result_from_path(intent.operation, route, output, self._inspector),
                explicit_output_path=explicit_output_path,
            )
        if intent.operation is ImageOperation.PALETTE:
            output = self._images.quantize(intent.input_path, intent.output_path, intent.colors)
            return self._copy_explicit_output(
                _result_from_path(intent.operation, route, output, self._inspector),
                explicit_output_path=explicit_output_path,
            )
        if intent.operation is ImageOperation.COMPRESS:
            compressed = self._images.compress(
                intent.input_path, intent.output_path, intent.max_bytes
            )
            info = _info_to_dict(self._inspector.inspect(compressed.path))
            info.update({
                "original_size_bytes": compressed.original_size_bytes,
                "file_size_bytes": compressed.file_size_bytes,
                "max_bytes": intent.max_bytes,
                "limit_met": compressed.limit_met,
                "bytes_saved": compressed.original_size_bytes - compressed.file_size_bytes,
            })
            result = ImageTaskResult(
                operation=intent.operation.value,
                status="completed" if compressed.limit_met else "limit_not_met",
                adapter_id=route.adapter_id,
                model_id=None,
                output_path=str(compressed.path),
                details=info,
            )
            return self._copy_explicit_output(
                result, explicit_output_path=explicit_output_path
            )
        if intent.operation is ImageOperation.INSPECT:
            info = self._inspector.inspect(intent.input_path)
            return ImageTaskResult(
                operation=intent.operation.value,
                status="completed",
                adapter_id=route.adapter_id,
                model_id=None,
                output_path=None,
                details=_info_to_dict(info),
            )
        raise ApplicationError(f"Operation is not implemented: {intent.operation.value}")

    def _copy_explicit_output(
        self,
        result: ImageTaskResult,
        *,
        explicit_output_path: bool,
    ) -> ImageTaskResult:
        if not explicit_output_path or result.output_path is None:
            return result

        source = Path(result.output_path).expanduser()
        output_dir = Path(self._config.output_dir).expanduser()
        try:
            source.resolve().relative_to(output_dir.resolve())
        except ValueError:
            copied = OutputWriter().copy_new(source, output_dir)
        else:
            return result

        details = dict(result.details)
        details["additional_output_path"] = str(copied)
        return replace(result, details=details)


def _default_output_path(intent: ImageIntent, output_dir: str) -> Path | None:
    """Choose a descriptive, non-overwriting destination inside the configured output directory."""
    if intent.operation is ImageOperation.INSPECT:
        return None

    source = Path(intent.input_path).expanduser() if intent.input_path else None
    source_stem = source.stem if source is not None else "generated"
    source_suffix = source.suffix.lower() if source is not None else ".png"

    if intent.operation is ImageOperation.GENERATE:
        stem, suffix = "generated", ".png"
    elif intent.operation is ImageOperation.UPSCALE:
        stem, suffix = f"{source_stem}-upscaled", ".png"
    elif intent.operation is ImageOperation.RESIZE:
        stem = f"{source_stem}-resized-{intent.width}x{intent.height}"
        suffix = source_suffix or ".png"
    elif intent.operation is ImageOperation.CONVERT:
        extension = {
            "jpeg": ".jpg", "jpg": ".jpg", "png": ".png",
            "webp": ".webp", "tiff": ".tiff", "bmp": ".bmp", "gif": ".gif",
        }.get((intent.format or "").strip().casefold())
        if extension is None:
            raise ValueError(f"Cannot determine output extension for format: {intent.format!r}")
        stem, suffix = f"{source_stem}-converted", extension
    elif intent.operation is ImageOperation.PALETTE:
        stem, suffix = f"{source_stem}-{intent.colors}-colors", ".png"
    elif intent.operation is ImageOperation.COMPRESS:
        suffix = source_suffix if source_suffix in {".png", ".jpg", ".jpeg", ".webp"} else ".png"
        stem = f"{source_stem}-compressed"
    else:
        return None

    directory = Path(output_dir).expanduser()
    candidate = directory / f"{stem}{suffix}"
    index = 2
    while candidate.exists():
        candidate = directory / f"{stem}-{index}{suffix}"
        index += 1
    return candidate


def _missing_fields(intent: ImageIntent) -> list[str]:
    required: dict[ImageOperation, tuple[str, ...]] = {
        ImageOperation.GENERATE: ("output_path",),
        ImageOperation.UPSCALE: ("output_path",),
        ImageOperation.RESIZE: ("width", "height", "output_path"),
        ImageOperation.CONVERT: ("format", "output_path"),
        ImageOperation.PALETTE: ("colors", "output_path"),
        ImageOperation.COMPRESS: ("max_bytes", "output_path"),
        ImageOperation.INSPECT: (),
    }
    return [name for name in required[intent.operation] if getattr(intent, name) is None]


def _require_model(route: Route):
    if route.model is None:
        raise ApplicationError(f"Route {route.adapter_id!r} has no model")
    return route.model


def _intent_to_dict(intent: ImageIntent) -> dict[str, Any]:
    return {
        name: (value.value if isinstance(value, ImageOperation) else value)
        for name, value in ((field, getattr(intent, field)) for field in intent.__dataclass_fields__)
    }


def _info_to_dict(info: Any) -> dict[str, Any]:
    return {
        "width": info.width,
        "height": info.height,
        "format": info.format,
        "mode": info.mode,
        "file_size_bytes": info.file_size_bytes,
    }


def _result_from_image(intent: ImageIntent, route: Route, result: Any) -> ImageTaskResult:
    operation = intent.operation
    return ImageTaskResult(
        operation=operation.value,
        status="completed",
        adapter_id=route.adapter_id,
        model_id=result.model_id,
        output_path=str(result.path),
        details={
            "width": result.width,
            "height": result.height,
            "format": result.format,
            "mode": result.mode,
            "file_size_bytes": result.file_size_bytes,
            **({"generation_parameters": {
                name: getattr(intent, name)
                for name in ("width", "height", "steps", "cfg_scale", "seed")
                if getattr(intent, name) is not None
            }} if operation is ImageOperation.GENERATE else {}),
        },
    )


def _result_from_path(
    operation: ImageOperation,
    route: Route,
    output: Path,
    inspector: ImageInspector,
) -> ImageTaskResult:
    info = inspector.inspect(output)
    return ImageTaskResult(
        operation=operation.value,
        status="completed",
        adapter_id=route.adapter_id,
        model_id=None,
        output_path=str(output),
        details=_info_to_dict(info),
    )
