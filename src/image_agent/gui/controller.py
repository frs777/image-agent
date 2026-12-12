from __future__ import annotations

import tempfile
import time
import traceback
import warnings
from collections.abc import Callable, Mapping
from math import isfinite
from pathlib import Path
from threading import Event
from typing import Any

from PySide6.QtCore import (
    Property,
    QObject,
    QRunnable,
    QStandardPaths,
    QThreadPool,
    QUrl,
    Signal,
    Slot,
)

from ..application import ImageApplication, ImageTaskResult
from ..image_ops import available_image_output_formats, preferred_output_extension
from ..intent import ImageIntent
from ..lemonade import LemonadeAPIError, LemonadeConnectionError
from ..models import ModelInfo, native_upscale_factor
from ..storage import OutputWriter


def _generation_defaults(options: Any) -> dict[str, int | float]:
    if not isinstance(options, Mapping):
        return {}
    defaults: dict[str, int | float] = {}
    steps = options.get("steps")
    if isinstance(steps, int) and not isinstance(steps, bool) and steps > 0:
        defaults["steps"] = steps
    cfg_scale = options.get("cfg_scale")
    if (
        isinstance(cfg_scale, (int, float))
        and not isinstance(cfg_scale, bool)
        and isfinite(cfg_scale)
        and cfg_scale >= 0
    ):
        defaults["cfg_scale"] = cfg_scale
    return defaults


def _format_worker_error(error: Exception, traceback_text: str) -> str:
    detail = f"{type(error).__name__}: {error}"
    if isinstance(error, LemonadeConnectionError) and "timed out" in str(error).casefold():
        summary = (
            "Przekroczono czas oczekiwania na odpowiedź Lemonade podczas pracy modelu LLM. "
            "Sprawdź obciążenie i dostępny kontekst modelu."
        )
    elif isinstance(error, LemonadeAPIError) and "context_length_exceeded" in str(error):
        summary = (
            "Żądanie przekracza dostępny kontekst wybranego modelu LLM Lemonade. "
            "Skróć opis lub wybierz model z większym kontekstem."
        )
    else:
        summary = detail
    return f"{summary}\n\n{detail}\n\n{traceback_text}"


class _WorkerSignals(QObject):
    succeeded = Signal(object, float, object)
    failed = Signal(str)


class _Worker(QRunnable):
    def __init__(self, function: Callable[[], Any]) -> None:
        super().__init__()
        self.function = function
        self.signals = _WorkerSignals()

    @Slot()
    def run(self) -> None:
        started = time.perf_counter()
        try:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always")
                result = self.function()
            elapsed = time.perf_counter() - started
            self.signals.succeeded.emit(
                result, elapsed, [str(item.message) for item in captured]
            )
        except Exception as error:  # noqa: BLE001 - worker boundary must surface all task failures
            self.signals.failed.emit(
                _format_worker_error(error, traceback.format_exc())
            )


class ImageAgentController(QObject):
    busyChanged = Signal()
    statusChanged = Signal()
    errorChanged = Signal()
    warningChanged = Signal()
    modelsChanged = Signal()
    previewChanged = Signal()
    metadataChanged = Signal()
    savedPathChanged = Signal()
    previewReady = Signal()
    operationFailed = Signal()
    saveFinished = Signal()
    overwriteConfirmationRequested = Signal(str)

    SUPPORTED_FORMATS = available_image_output_formats()
    LOCAL_UPSCALE_MODEL = "Real-ESRGAN v3 (local)"
    PREFERRED_INTERPRETER_MODEL = "Qwen2.5-1.5B"

    def __init__(
        self,
        application: ImageApplication | None = None,
        *,
        staging_root: str | Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._application = application or ImageApplication()
        self._pool = QThreadPool.globalInstance()
        self._worker: _Worker | None = None
        self._success_handler: Callable[[Any, float, list[str]], None] | None = None
        self._staging_root = Path(staging_root) if staging_root is not None else None
        self._staging_directory: tempfile.TemporaryDirectory[str] | None = None
        self._busy = False
        self._status = "Gotowy"
        self._error = ""
        self._warning = ""
        self._generation_models: list[str] = []
        self._generation_model_defaults: dict[str, dict[str, int | float]] = {}
        self._interpreter_models: list[str] = []
        self._upscale_models: list[str] = []
        self._upscale_model_infos: dict[str, ModelInfo] = {}
        self._preview_path = ""
        self._preview_url = ""
        self._result_format = ""
        self._result_dimensions = ""
        self._result_file_size = ""
        self._result_execution_time = ""
        self._saved_path = ""
        self._preserve_preview_on_failure = False
        self._generation_active = False
        self._cancel_requested = False
        self._generation_cancel_event: Event | None = None
        self._generation_model_ids: tuple[str, ...] = ()
        self._cancel_worker: _Worker | None = None
        self._cancel_operation_finished = False
        self._cancel_unload_finished = False
        self._cancel_unload_error = ""
        self._cancel_followup_unload_started = False

    @Property(bool, notify=busyChanged)
    def generationActive(self) -> bool:
        return self._generation_active

    @Property(bool, notify=busyChanged)
    def cancelRequested(self) -> bool:
        return self._cancel_requested

    @Property(str, constant=True)
    def picturesFolderUrl(self) -> str:
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        if not folder:
            folder = str(Path.home() / "Pictures")
        return QUrl.fromLocalFile(folder).toString()

    @Property(str, constant=True)
    def iconUrl(self) -> str:
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "image-agent.svg"
        return QUrl.fromLocalFile(str(icon_path)).toString() if icon_path.is_file() else ""

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @Property(str, notify=errorChanged)
    def error(self) -> str:
        return self._error.splitlines()[0] if self._error else ""

    @Property(str, notify=errorChanged)
    def errorDetails(self) -> str:
        return self._error

    @Property(str, notify=warningChanged)
    def warning(self) -> str:
        return self._warning

    @Property(list, notify=modelsChanged)
    def generationModels(self) -> list[str]:
        return list(self._generation_models)

    @Slot(str, result="QVariantMap")
    def generationDefaults(self, model_id: str) -> dict[str, int | float]:
        """Return only valid Steps and CFG defaults published for one image model."""
        return dict(self._generation_model_defaults.get(model_id, {}))

    @Property(list, notify=modelsChanged)
    def interpreterModels(self) -> list[str]:
        return list(self._interpreter_models)

    @Property(str, constant=True)
    def preferredInterpreterModel(self) -> str:
        return self.PREFERRED_INTERPRETER_MODEL

    @Property(list, notify=modelsChanged)
    def upscaleModels(self) -> list[str]:
        return list(self._upscale_models)

    @Property(str, constant=True)
    def localUpscaleModel(self) -> str:
        return self.LOCAL_UPSCALE_MODEL

    @Slot(str, bool, result=list)
    def generationUpscaleScaleOptions(
        self, model_id: str, english: bool = False
    ) -> list[str]:
        return self.upscaleScaleOptions(model_id, english)

    @Slot(str, bool, result=list)
    def upscaleScaleOptions(self, model_id: str, english: bool = False) -> list[str]:
        """Expose only scales supported by the selected upscaler."""
        custom_label = "Custom multiplier…" if english else "Własny mnożnik…"
        if model_id == self.LOCAL_UPSCALE_MODEL:
            return ["2", "3", "4", "8", "16", custom_label]

        model = self._upscale_model_infos.get(model_id)
        if model is None:
            return []
        factor_spec = model.recipe_options.get("upscale_factor")
        if factor_spec is not None:
            minimum = factor_spec.get("minimum") if isinstance(factor_spec, Mapping) else None
            maximum = factor_spec.get("maximum") if isinstance(factor_spec, Mapping) else None
            factors = [value for value in (2, 3, 4, 8, 16)
                       if (minimum is None or value >= minimum)
                       and (maximum is None or value <= maximum)]
            return [str(value) for value in factors] + [custom_label]

        native_factor = native_upscale_factor(model)
        return [f"{native_factor:g}"] if native_factor is not None else []

    @Property(list, constant=True)
    def outputFormats(self) -> list[str]:
        return list(self.SUPPORTED_FORMATS)

    @Property(list, constant=True)
    def outputFormatFilters(self) -> list[str]:
        return [
            f"{image_format} (*{self._format_extension(image_format)})"
            for image_format in self.SUPPORTED_FORMATS
        ]

    @Property(str, notify=previewChanged)
    def previewPath(self) -> str:
        return self._preview_path

    @Property(str, notify=previewChanged)
    def previewUrl(self) -> str:
        return self._preview_url

    @Property(str, notify=metadataChanged)
    def resultFormat(self) -> str:
        return self._result_format

    @Property(str, notify=metadataChanged)
    def resultExtension(self) -> str:
        image_format = self._result_format or "PNG"
        return self._format_extension(image_format).lstrip(".")

    @Slot(str, result=str)
    def suggestedSaveFile(self, current_folder_url: str) -> str:
        folder_path = self._local_file_path(current_folder_url)
        pictures_path = self._local_file_path(self.picturesFolderUrl)
        folder = Path(folder_path) if folder_path else Path(pictures_path)
        if not folder.is_dir():
            folder = Path(pictures_path) if Path(pictures_path).is_dir() else Path.home()
        stem = Path(self._preview_path).stem if self._preview_path else "image"
        return QUrl.fromLocalFile(
            str(folder / f"{stem}{self._format_extension(self._result_format or 'PNG')}")
        ).toString()

    @Property(str, notify=metadataChanged)
    def resultDimensions(self) -> str:
        return self._result_dimensions

    @Property(str, notify=metadataChanged)
    def resultFileSize(self) -> str:
        return self._result_file_size

    @Property(str, notify=metadataChanged)
    def resultExecutionTime(self) -> str:
        return self._result_execution_time

    @Property(str, notify=savedPathChanged)
    def savedPath(self) -> str:
        return self._saved_path

    @Slot()
    def refreshModels(self) -> None:
        if self._busy:
            return

        def load() -> dict[str, Any]:
            generation_models = self._application.generation_models()
            upscale_models = self._application.upscale_models()
            return {
                "generation": [model.id for model in generation_models],
                "generation_defaults": {
                    model.id: _generation_defaults(model.recipe_options)
                    for model in generation_models
                },
                "interpreter": [model.id for model in self._application.interpreter_models()],
                "upscale": [model.id for model in upscale_models] + [self.LOCAL_UPSCALE_MODEL],
                "upscale_infos": {model.id: model for model in upscale_models},
            }

        def loaded(models: dict[str, Any], _elapsed: float, _warnings: list[str]) -> None:
            self._generation_models = models["generation"]
            self._generation_model_defaults = models["generation_defaults"]
            interpreter_models = models["interpreter"]
            preferred = self.PREFERRED_INTERPRETER_MODEL.casefold()
            self._interpreter_models = sorted(
                interpreter_models,
                key=lambda model_id: (
                    preferred not in model_id.casefold(),
                    model_id.casefold(),
                ),
            )
            self._upscale_models = models["upscale"]
            self._upscale_model_infos = models["upscale_infos"]
            self.modelsChanged.emit()
            self._set_status("Modele odświeżone")

        self._launch(load, loaded, "Pobieranie katalogu modeli")

    @Slot(str, str, str, str, str, str, str, str, str, str)
    def startGeneration(
        self,
        prompt: str,
        model_id: str,
        interpreter_model_id: str,
        width_text: str,
        height_text: str,
        steps_text: str,
        cfg_scale_text: str,
        output_format: str,
        upscale_model_id: str = "",
        upscale_factor_text: str = "0",
    ) -> None:
        if self._busy:
            self._set_error("Inna operacja jest już wykonywana")
            return
        if self._preview_path:
            self.discardPreview()
        if not self._can_start_operation():
            return
        if not prompt.strip():
            self._set_error("Prompt nie może być pusty")
            return
        if not model_id or not interpreter_model_id:
            self._set_error("Wybierz model graficzny i model LLM")
            return
        try:
            output_format = self._normalize_format(output_format)
            width = self._optional_int(width_text, "szerokość")
            height = self._optional_int(height_text, "wysokość")
            defaults = self._generation_model_defaults.get(model_id, {})
            steps = self._optional_int(steps_text, "liczba kroków")
            cfg_scale = self._optional_float(cfg_scale_text, "Skala CFG")
            upscale_factor = float(upscale_factor_text or "0")
            if not isfinite(upscale_factor) or upscale_factor < 0:
                raise ValueError("Mnożnik skalowania musi być skończoną liczbą nieujemną")
            if 0 < upscale_factor <= 1:
                raise ValueError("Mnożnik skalowania musi wynosić 0 lub być większy od 1")
            if steps is None:
                steps = defaults.get("steps")
            if cfg_scale is None:
                cfg_scale = defaults.get("cfg_scale")
        except ValueError as error:
            self._set_error(str(error))
            return
        if (width is None) != (height is None):
            self._set_error("Podaj jednocześnie szerokość i wysokość")
            return
        if upscale_factor > 0 and not upscale_model_id:
            self._set_error("Wybierz model skalujący")
            return
        staging = self._new_staging_directory()
        generated_path = staging / "generated.png"
        extension = self._format_extension(output_format)
        final_path = staging / f"generated{extension}"
        model_ids = tuple(dict.fromkeys(
            [interpreter_model_id, model_id]
            + ([upscale_model_id] if upscale_factor > 0
               and upscale_model_id != self.LOCAL_UPSCALE_MODEL else [])
        ))
        cancel_event = Event()
        self._generation_cancel_event = cancel_event
        self._generation_model_ids = model_ids
        self._generation_active = True
        self._cancel_requested = False
        self._cancel_operation_finished = False
        self._cancel_unload_finished = False
        self._cancel_unload_error = ""
        self.busyChanged.emit()

        def generate() -> ImageTaskResult:
            try:
                if cancel_event.is_set():
                    raise RuntimeError("Generation cancelled")
                result = self._application.generate_from_prompt(
                    prompt.strip(),
                    model_id=model_id,
                    interpreter_model_id=interpreter_model_id,
                    width=width,
                    height=height,
                    steps=steps,
                    cfg_scale=cfg_scale,
                    output_path=str(generated_path),
                    copy_explicit_output=False,
                )
                self._require_completed_result(result)
                if cancel_event.is_set():
                    raise RuntimeError("Generation cancelled")
                if upscale_factor > 0:
                    upscaled_path = staging / "generated-upscaled.png"
                    if upscale_model_id == self.LOCAL_UPSCALE_MODEL:
                        preset = f"{upscale_factor:.15g}x"
                        self._application.validate_processing(resize_preset=preset)
                        result = self._application.process_file(
                            str(generated_path),
                            resize_preset=preset,
                            output_path=str(upscaled_path),
                        )
                    else:
                        intent = ImageIntent.from_mapping({
                            "operation": "upscale",
                            "input_path": str(generated_path),
                            "output_path": str(upscaled_path),
                            "model_id": upscale_model_id,
                            "upscale_factor": upscale_factor,
                        })
                        result = self._application.execute_intent(
                            intent, copy_explicit_output=False
                        )
                    self._require_completed_result(result)
                    if cancel_event.is_set():
                        raise RuntimeError("Generation cancelled")
                if output_format != "PNG":
                    result = self._application.process_file(
                        result.output_path,
                        output_format=output_format,
                        output_path=str(final_path),
                    )
                    self._require_completed_result(result)
                    if cancel_event.is_set():
                        raise RuntimeError("Generation cancelled")
                return result
            finally:
                if not cancel_event.is_set():
                    self._application.unload_models(model_ids)

        self._start_preview_task(generate, "Generowanie obrazu")

    @Slot()
    def cancelGeneration(self) -> None:
        if not self._busy or not self._generation_active or self._cancel_requested:
            return
        if not self._generation_model_ids:
            self._set_error("Brak listy modeli do wyładowania")
            return
        self._cancel_requested = True
        if self._generation_cancel_event is not None:
            self._generation_cancel_event.set()
        self._cancel_operation_finished = False
        self._cancel_unload_finished = False
        self._cancel_unload_error = ""
        self._cancel_followup_unload_started = False
        self.busyChanged.emit()
        self._set_error("")
        self._set_status("Wyładowywanie modeli — bieżący krok może się dokończyć")

        worker = _Worker(
            lambda: self._application.unload_models(self._generation_model_ids)
        )
        worker.signals.succeeded.connect(self._handle_cancel_unload_success)
        worker.signals.failed.connect(self._handle_cancel_unload_failure)
        self._cancel_worker = worker
        self._pool.start(worker)

    @Slot(object, float, object)
    def _handle_cancel_unload_success(
        self, _result: Any, _elapsed: float, _warnings: list[str]
    ) -> None:
        self._cancel_unload_finished = True
        self._cancel_worker = None
        if self._cancel_followup_unload_started:
            self._cancel_unload_error = ""
        self._finish_cancel_if_ready()

    @Slot(str)
    def _handle_cancel_unload_failure(self, details: str) -> None:
        self._cancel_unload_finished = True
        self._cancel_unload_error = details
        self._cancel_worker = None
        self._finish_cancel_if_ready()

    def _finish_cancel_if_ready(self) -> None:
        if not self._cancel_operation_finished or not self._cancel_unload_finished:
            return
        if not self._cancel_followup_unload_started:
            self._cancel_followup_unload_started = True
            self._cancel_unload_finished = False
            self._set_status("Końcowe wyładowywanie modeli")
            worker = _Worker(
                lambda: self._application.unload_models(self._generation_model_ids)
            )
            worker.signals.succeeded.connect(self._handle_cancel_unload_success)
            worker.signals.failed.connect(self._handle_cancel_unload_failure)
            self._cancel_worker = worker
            self._pool.start(worker)
            return
        self._success_handler = None
        self._worker = None
        self._cancel_worker = None
        self._cleanup_staging()
        self._preview_path = ""
        self._preview_url = ""
        self._saved_path = ""
        self._clear_metadata()
        self._generation_active = False
        self._cancel_requested = False
        self._generation_cancel_event = None
        self._generation_model_ids = ()
        self._cancel_operation_finished = False
        self._cancel_unload_finished = False
        self._cancel_followup_unload_started = False
        self.previewChanged.emit()
        self.savedPathChanged.emit()
        if self._cancel_unload_error:
            self._set_error(self._cancel_unload_error)
            self._set_status("Nie udało się wyładować modeli")
            self.operationFailed.emit()
        else:
            self._set_error("")
            self._set_status("Generowanie anulowane")
        self._set_busy(False)

    @Slot(str, str, float)
    def startUpscale(self, source_path: str, model_id: str, factor: float) -> None:
        if not self._can_start_operation():
            return
        source_path = self._local_file_path(source_path)
        if not source_path or not Path(source_path).is_file():
            self._set_error("Wybierz istniejący obraz źródłowy")
            return
        if not model_id:
            self._set_error("Wybierz model skalujący")
            return
        if not isfinite(factor) or factor <= 1:
            self._set_error("Mnożnik skali musi być skończoną liczbą większą od 1")
            return
        staging = self._new_staging_directory()
        output_path = staging / f"{Path(source_path).stem}-upscaled.png"

        def upscale() -> ImageTaskResult:
            if model_id == self.LOCAL_UPSCALE_MODEL:
                preset = f"{factor:.15g}x"
                self._application.validate_processing(resize_preset=preset)
                result = self._application.process_file(
                    source_path,
                    resize_preset=preset,
                    output_path=str(output_path),
                )
            else:
                intent = ImageIntent.from_mapping({
                    "operation": "upscale",
                    "input_path": source_path,
                    "output_path": str(output_path),
                    "model_id": model_id,
                    "upscale_factor": factor,
                })
                result = self._application.execute_intent(
                    intent, copy_explicit_output=False
                )
            self._require_completed_result(result)
            return result

        self._start_preview_task(upscale, "Skalowanie obrazu")

    @Slot(str, str)
    def startConvert(self, source_path: str, output_format: str) -> None:
        if not self._can_start_operation():
            return
        source_path = self._local_file_path(source_path)
        if not source_path or not Path(source_path).is_file():
            self._set_error("Wybierz istniejący obraz źródłowy")
            return
        try:
            output_format = self._normalize_format(output_format)
        except ValueError as error:
            self._set_error(str(error))
            return
        staging = self._new_staging_directory()
        output_path = staging / (
            f"{Path(source_path).stem}-converted{self._format_extension(output_format)}"
        )

        def convert() -> ImageTaskResult:
            intent = ImageIntent.from_mapping({
                "operation": "convert",
                "input_path": source_path,
                "output_path": str(output_path),
                "format": output_format,
            })
            result = self._application.execute_intent(
                intent, copy_explicit_output=False
            )
            self._require_completed_result(result)
            return result

        self._start_preview_task(convert, "Konwersja obrazu")

    @Slot(str, bool)
    def savePreview(self, destination_path: str, overwrite_existing: bool = False) -> None:
        if self._busy:
            return
        if not self._preview_path or not Path(self._preview_path).is_file():
            self._set_error("Brak wyniku do zapisania")
            return
        destination_path = self._local_file_path(destination_path)
        destination = Path(destination_path) if destination_path else None
        if destination is None or not destination.name or not destination.parent.is_dir():
            self._set_error("Wybierz prawidłową ścieżkę pliku docelowego")
            return
        if (destination.exists() or destination.is_symlink()) and not overwrite_existing:
            self._set_error("")
            self.overwriteConfirmationRequested.emit(str(destination))
            return
        source = self._preview_path

        def save() -> Path:
            writer = OutputWriter()
            if overwrite_existing:
                return writer.copy_to_replace(source, destination)
            return writer.copy_to_new(source, destination)

        def saved(path: Path, _elapsed: float, _warnings: list[str]) -> None:
            self._saved_path = str(path)
            self._preview_path = str(path)
            self._preview_url = QUrl.fromLocalFile(str(path)).toString()
            self._cleanup_staging()
            self.savedPathChanged.emit()
            self.previewChanged.emit()
            self._set_status("Zapisano wynik")
            self.saveFinished.emit()

        self._launch(
            save, saved, "Zapisywanie zaakceptowanego wyniku",
            preserve_preview_on_failure=True,
        )

    @Slot()
    def discardPreview(self) -> None:
        if self._busy:
            return
        self._cleanup_staging()
        self._preview_path = ""
        self._preview_url = ""
        self._saved_path = ""
        self._clear_metadata()
        self.previewChanged.emit()
        self.savedPathChanged.emit()
        self._set_status("Wynik odrzucony")

    def _start_preview_task(
        self,
        function: Callable[[], ImageTaskResult],
        status: str,
    ) -> None:
        if self._preview_path:
            self._set_error("Najpierw zapisz lub odrzuć bieżący podgląd")
            return

        def completed(
            result: ImageTaskResult, elapsed: float, warning_list: list[str]
        ) -> None:
            if not isinstance(result, ImageTaskResult):
                raise TypeError("Image operation returned an invalid result object")
            if result.output_path is None or not Path(result.output_path).is_file():
                raise FileNotFoundError("Operation completed without a readable output image")
            self._preview_path = result.output_path
            self._preview_url = QUrl.fromLocalFile(result.output_path).toString()
            self._result_format = str(result.details.get("format") or "")
            width = result.details.get("width")
            height = result.details.get("height")
            self._result_dimensions = (
                f"{width} × {height}" if width is not None and height is not None else ""
            )
            size = result.details.get("file_size_bytes")
            self._result_file_size = self._format_size(size)
            self._result_execution_time = f"{elapsed:.2f} s"
            self._warning = "\n".join(warning_list)
            self.metadataChanged.emit()
            self.warningChanged.emit()
            self.previewChanged.emit()
            self._set_status("Gotowy podgląd — zapisz lub odrzuć")
            self.previewReady.emit()

        self._launch(function, completed, status)

    def _launch(
        self,
        function: Callable[[], Any],
        success_handler: Callable[[Any, float, list[str]], None],
        status: str,
        *,
        preserve_preview_on_failure: bool = False,
    ) -> None:
        if self._busy:
            return
        self._preserve_preview_on_failure = preserve_preview_on_failure
        self._set_error("")
        self._set_warning("")
        self._success_handler = success_handler
        worker = _Worker(function)
        worker.signals.succeeded.connect(self._handle_success)
        worker.signals.failed.connect(self._handle_failure)
        self._worker = worker
        self._set_busy(True)
        self._set_status(status)
        self._pool.start(worker)

    @Slot(object, float, object)
    def _handle_success(
        self, result: Any, elapsed: float, warning_list: list[str]
    ) -> None:
        if self._cancel_requested:
            self._success_handler = None
            self._worker = None
            self._cancel_operation_finished = True
            self._finish_cancel_if_ready()
            return
        handler = self._success_handler
        self._success_handler = None
        try:
            if handler is not None:
                handler(result, elapsed, warning_list)
        except Exception as error:  # noqa: BLE001 - keep controller state consistent on handler errors
            self._handle_failure(f"{type(error).__name__}: {error}")
            return
        self._worker = None
        self._preserve_preview_on_failure = False
        if self._generation_active:
            self._generation_active = False
            self._generation_cancel_event = None
            self._generation_model_ids = ()
        self._set_busy(False)

    @Slot(str)
    def _handle_failure(self, details: str) -> None:
        if self._cancel_requested:
            self._success_handler = None
            self._worker = None
            self._cancel_operation_finished = True
            self._finish_cancel_if_ready()
            return
        self._success_handler = None
        self._worker = None
        if not self._preserve_preview_on_failure:
            self._cleanup_staging()
        self._preserve_preview_on_failure = False
        if self._generation_active:
            self._generation_active = False
            self._generation_cancel_event = None
            self._generation_model_ids = ()
        self._set_error(details)
        self._set_status("Błąd operacji")
        self._set_busy(False)
        self.operationFailed.emit()

    def _can_start_operation(self) -> bool:
        if self._busy:
            self._set_error("Inna operacja jest już wykonywana")
            return False
        if self._preview_path:
            self._set_error("Najpierw zapisz lub odrzuć bieżący podgląd")
            return False
        return True

    def _new_staging_directory(self) -> Path:
        if self._staging_directory is not None:
            self._cleanup_staging()
        kwargs = {}
        if self._staging_root is not None:
            self._staging_root.mkdir(parents=True, exist_ok=True)
            kwargs["dir"] = str(self._staging_root)
        self._staging_directory = tempfile.TemporaryDirectory(
            prefix="image-agent-preview-", **kwargs
        )
        return Path(self._staging_directory.name)

    def _cleanup_staging(self) -> None:
        if self._staging_directory is not None:
            self._staging_directory.cleanup()
            self._staging_directory = None

    def _clear_metadata(self) -> None:
        self._result_format = ""
        self._result_dimensions = ""
        self._result_file_size = ""
        self._result_execution_time = ""
        self.metadataChanged.emit()

    def _set_busy(self, value: bool) -> None:
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _set_status(self, value: str) -> None:
        if self._status != value:
            self._status = value
            self.statusChanged.emit()

    def _set_error(self, value: str) -> None:
        self._error = value
        self.errorChanged.emit()

    def _set_warning(self, value: str) -> None:
        self._warning = value
        self.warningChanged.emit()

    @staticmethod
    def _require_completed_result(result: ImageTaskResult) -> None:
        if result.status != "completed":
            detail = result.to_dict()
            raise RuntimeError(
                f"Image operation did not complete (status={result.status}): {detail}"
            )

    @classmethod
    def _normalize_format(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized in {"JPG", "JPE"}:
            normalized = "JPEG"
        if normalized not in cls.SUPPORTED_FORMATS:
            raise ValueError(f"Nieobsługiwany format obrazu: {value!r}")
        return normalized

    @staticmethod
    def _format_extension(value: str) -> str:
        return preferred_output_extension(value)

    @staticmethod
    def _local_file_path(value: str) -> str:
        if not value:
            return ""
        selected_url = QUrl(value)
        return selected_url.toLocalFile() if selected_url.isLocalFile() else value

    @staticmethod
    def _optional_int(value: str, label: str) -> int | None:
        if not value.strip():
            return None
        try:
            result = int(value)
        except ValueError as error:
            raise ValueError(f"{label} musi być liczbą całkowitą") from error
        if result <= 0:
            raise ValueError(f"{label} musi być większa od zera")
        return result

    @staticmethod
    def _optional_float(value: str, label: str) -> float | None:
        if not value.strip():
            return None
        try:
            result = float(value)
        except ValueError as error:
            raise ValueError(f"{label} musi być liczbą") from error
        if result < 0:
            raise ValueError(f"{label} nie może być ujemny")
        return result

    @staticmethod
    def _format_size(value: Any) -> str:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return ""
        if value < 1024:
            return f"{value} B"
        if value < 1024 * 1024:
            return f"{value / 1024:.1f} KB"
        return f"{value / (1024 * 1024):.2f} MB"
