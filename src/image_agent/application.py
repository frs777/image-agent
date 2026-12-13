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
from .lemonade import LemonadeClient, RequestCancellation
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

    def unload_models(self, model_ids: tuple[str, ...] | list[str]) -> dict[str, Any]:
        """Unload only the named Lemonade models used by one GUI operation."""
        results = []
        for model_id in dict.fromkeys(model_ids):
            results.append(self._client.unload_model(model_id))
        return {"status": "success", "models": results}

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

    def upscale_models(self):
        """Return currently downloaded models that support image upscaling."""
        catalog = ModelCatalog.from_api_payload(self._client.get_models())
        return catalog.models_for("upscaling")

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
                outscales=(plan["outscale"],), denoise_strength=denoise_strength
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
                outscales=(plan["outscale"],), denoise_strength=denoise_strength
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
                scale = plan["outscale"]
                intermediate = Path(temporary_dir) / "upscaled.png"
                self._realesrgan.upscale(
                    current_path,
                    intermediate,
                    outscale=scale,
                    denoise_strength=denoise_strength,
                )
                actual = self._inspector.inspect(intermediate)
                expected = (round(source_info.width * scale), round(source_info.height * scale))
                if (actual.width, actual.height) != expected:
                    raise ApplicationError(
                        f"Real-ESRGAN v3 returned {actual.width}x{actual.height}; "
                        f"expected {expected[0]}x{expected[1]} for {scale}x output"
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
            "upscale_passes": 1 if plan else 0,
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
        interpreter_model_id: str | None = None,
        copy_explicit_output: bool = True,
        temporary_output_dir: str | None = None,
    ) -> ImageTaskResult:
        catalog = ModelCatalog.from_api_payload(self._client.get_models())
        if interpreter_model_id is not None:
            selected = catalog.by_id(interpreter_model_id)
            if selected is None or not selected.downloaded or "chat" not in selected.labels:
                raise ApplicationError(
                    f"Interpreter model {interpreter_model_id!r} is not a downloaded chat model"
                )
            had_model_id = hasattr(self._interpreter, "model_id")
            previous_model_id = getattr(self._interpreter, "model_id", None)
            self._interpreter.model_id = selected.id
            try:
                intent = self._interpreter.interpret(user_text, catalog)
            finally:
                if had_model_id:
                    self._interpreter.model_id = previous_model_id
                else:
                    delattr(self._interpreter, "model_id")
        else:
            if self._uses_configured_interpreter:
                self._interpreter.model_id = resolve_chat_model(
                    catalog, self._config.interpreter_model
                )
            intent = self._interpreter.interpret(user_text, catalog)
        if overrides:
            intent_values = _intent_to_dict(intent)
            unsupported = set(overrides) - {
                "model_id", "width", "height", "steps", "cfg_scale", "seed", "output_path"
            }
            if unsupported:
                raise ApplicationError(
                    "Unsupported CLI override(s): " + ", ".join(sorted(unsupported))
                )
            if intent.operation is not ImageOperation.GENERATE and set(overrides) - {"output_path"}:
                raise ApplicationError(
                    "--model, --width, --height, --steps, --cfg-scale and --seed apply only to generate"
                )
            intent_values.update({
                key: value for key, value in overrides.items() if value is not None
            })
            intent = ImageIntent.from_mapping(intent_values)
        return self.execute_intent(
            intent,
            dry_run=dry_run,
            copy_explicit_output=copy_explicit_output,
            catalog=catalog,
            temporary_output_dir=temporary_output_dir,
        )

    def generate_from_prompt(
        self,
        user_text: str,
        *,
        model_id: str,
        interpreter_model_id: str,
        width: int | None = None,
        height: int | None = None,
        steps: int | None = None,
        cfg_scale: float | None = None,
        output_path: str,
        dry_run: bool = False,
        copy_explicit_output: bool = False,
        cancellation: RequestCancellation | None = None,
    ) -> ImageTaskResult:
        """Translate and execute a GUI generation request without the full CLI intent prompt."""
        if not isinstance(user_text, str) or not user_text.strip():
            raise ValueError("user_text must be a non-empty string")
        model_payload = (
            self._client.get_models()
            if cancellation is None
            else self._client.get_models(cancellation=cancellation)
        )
        catalog = ModelCatalog.from_api_payload(model_payload)
        image_model = catalog.by_id(model_id)
        if (
            image_model is None
            or not image_model.downloaded
            or "image" not in image_model.labels
            or "upscaling" in image_model.labels
        ):
            raise ApplicationError(
                f"Generation model {model_id!r} is not a downloaded image-generation model"
            )
        selected_interpreter = catalog.by_id(interpreter_model_id)
        if (
            selected_interpreter is None
            or not selected_interpreter.downloaded
            or "chat" not in selected_interpreter.labels
        ):
            raise ApplicationError(
                f"Interpreter model {interpreter_model_id!r} is not a downloaded chat model"
            )

        had_model_id = hasattr(self._interpreter, "model_id")
        previous_model_id = getattr(self._interpreter, "model_id", None)
        self._interpreter.model_id = selected_interpreter.id
        try:
            if cancellation is None:
                translated_prompt = self._interpreter.translate_generation_prompt(
                    user_text, image_model_id=image_model.id
                )
            else:
                translated_prompt = self._interpreter.translate_generation_prompt(
                    user_text, image_model_id=image_model.id,
                    cancellation=cancellation,
                )
        finally:
            if had_model_id:
                self._interpreter.model_id = previous_model_id
            else:
                delattr(self._interpreter, "model_id")

        intent = ImageIntent.from_mapping({
            "operation": "generate",
            "prompt": translated_prompt,
            "model_id": image_model.id,
            "width": width,
            "height": height,
            "steps": steps,
            "cfg_scale": cfg_scale,
            "output_path": output_path,
        })
        return self.execute_intent(
            intent,
            dry_run=dry_run,
            copy_explicit_output=copy_explicit_output,
            catalog=catalog,
            cancellation=cancellation,
        )

    def execute_intent(
        self,
        intent: ImageIntent,
        *,
        dry_run: bool = False,
        copy_explicit_output: bool = True,
        catalog: ModelCatalog | None = None,
        temporary_output_dir: str | None = None,
        cancellation: RequestCancellation | None = None,
    ) -> ImageTaskResult:
        """Execute a validated structured intent without invoking the language interpreter."""
        if not isinstance(intent, ImageIntent):
            raise TypeError("intent must be an ImageIntent")
        catalog = catalog or ModelCatalog.from_api_payload(self._client.get_models())
        if temporary_output_dir is not None and intent.output_path is not None:
            intent = replace(intent, output_path=None)
        explicit_output_path = intent.output_path is not None
        if intent.output_path is None:
            default_path = _default_output_path(
                intent, temporary_output_dir or self._config.output_dir
            )
            if default_path is not None:
                intent = ImageIntent.from_mapping({
                    **_intent_to_dict(intent),
                    "output_path": str(default_path),
                })
        try:
            route = self._router.select(
                intent.operation, catalog, requested_model=intent.model_id
            )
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
            if cancellation is None:
                result = self._generation.execute(intent, _require_model(route))
            else:
                result = self._generation.execute(
                    intent, _require_model(route), cancellation=cancellation
                )
            task_result = _result_from_image(intent, route, result)
        elif intent.operation is ImageOperation.UPSCALE:
            result = self._upscale.execute(intent, _require_model(route))
            task_result = _result_from_image(intent, route, result)
        elif intent.operation is ImageOperation.RESIZE:
            output = self._images.resize(
                intent.input_path, intent.output_path, intent.width, intent.height
            )
            task_result = _result_from_path(
                intent.operation, route, output, self._inspector
            )
        elif intent.operation is ImageOperation.CONVERT:
            output = self._images.convert(
                intent.input_path, intent.output_path, intent.format
            )
            task_result = _result_from_path(
                intent.operation, route, output, self._inspector
            )
        elif intent.operation is ImageOperation.PALETTE:
            output = self._images.quantize(
                intent.input_path, intent.output_path, intent.colors
            )
            task_result = _result_from_path(
                intent.operation, route, output, self._inspector
            )
        elif intent.operation is ImageOperation.COMPRESS:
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
            task_result = ImageTaskResult(
                operation=intent.operation.value,
                status="completed" if compressed.limit_met else "limit_not_met",
                adapter_id=route.adapter_id,
                model_id=None,
                output_path=str(compressed.path),
                details=info,
            )
        elif intent.operation is ImageOperation.INSPECT:
            info = self._inspector.inspect(intent.input_path)
            return ImageTaskResult(
                operation=intent.operation.value,
                status="completed",
                adapter_id=route.adapter_id,
                model_id=None,
                output_path=None,
                details=_info_to_dict(info),
            )
        else:
            raise ApplicationError(
                f"Operation is not implemented: {intent.operation.value}"
            )

        if copy_explicit_output:
            return self._copy_explicit_output(
                task_result, explicit_output_path=explicit_output_path
            )
        return task_result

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
