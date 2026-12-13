import time
from pathlib import Path
from threading import Event

import pytest
from PIL import Image
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QSignalSpy

from image_agent.application import ImageTaskResult
from image_agent.gui.controller import ImageAgentController
from image_agent.lemonade import LemonadeRequestCancelled
from image_agent.models import ModelInfo


@pytest.fixture(scope="module")
def qt_app():
    return QGuiApplication.instance() or QGuiApplication([])


class FakeApplication:
    def __init__(self):
        self.run_calls = []
        self.intent_calls = []
        self.process_calls = []
        self.unload_calls = []
        self._models = (
            ModelInfo("SD-Turbo", labels=("image",), downloaded=True),
            ModelInfo("Qwen3-4B", labels=("chat",), downloaded=True),
            ModelInfo("Upscale-2x", labels=("upscaling",), downloaded=True),
        )

    def unload_models(self, model_ids):
        self.unload_calls.append(tuple(model_ids))
        return {"status": "success"}

    def generation_models(self):
        return (self._models[0],)

    def interpreter_models(self):
        return (self._models[1],)

    def upscale_models(self):
        return (self._models[2],)

    def generate_from_prompt(self, prompt, **kwargs):
        return self.run(
            "Generate an image from this prompt: " + prompt,
            overrides={key: value for key, value in kwargs.items() if key in {
                "model_id", "width", "height", "steps", "cfg_scale", "output_path"
            }},
            interpreter_model_id=kwargs["interpreter_model_id"],
            copy_explicit_output=kwargs.get("copy_explicit_output", False),
        )

    def run(self, prompt, **kwargs):
        self.run_calls.append((prompt, kwargs))
        output = Path(kwargs["overrides"]["output_path"])
        Image.new("RGB", (16, 12), (10, 20, 30)).save(output)
        return ImageTaskResult(
            operation="generate",
            status="completed",
            adapter_id="lemonade.generate",
            model_id="SD-Turbo",
            output_path=str(output),
            details={
                "width": 16,
                "height": 12,
                "format": "PNG",
                "file_size_bytes": output.stat().st_size,
            },
        )

    def validate_processing(self, **kwargs):
        self.validation_calls = getattr(self, "validation_calls", [])
        self.validation_calls.append(kwargs)
        return {}

    def process_file(self, source_path, **kwargs):
        self.process_calls.append((source_path, dict(kwargs)))
        output = Path(kwargs["output_path"])
        output.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (16, 12), (40, 30, 20)).save(output)
        return ImageTaskResult(
            operation="postprocess",
            status="completed",
            adapter_id="local.realesrgan_v3",
            model_id="realesrgan-v3",
            output_path=str(output),
            details={
                "width": 16,
                "height": 12,
                "format": {
                    ".jpg": "JPEG",
                    ".webp": "WEBP",
                    ".tiff": "TIFF",
                }.get(output.suffix, "PNG"),
                "file_size_bytes": output.stat().st_size,
            },
        )

    def execute_intent(self, intent, **kwargs):
        self.intent_calls.append((intent, kwargs))
        output = Path(intent.output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (16, 12), (30, 20, 10)).save(output)
        return ImageTaskResult(
            operation=intent.operation.value,
            status="completed",
            adapter_id="local.convert" if intent.operation.value == "convert" else "lemonade.upscale",
            model_id=intent.model_id,
            output_path=str(output),
            details={
                "width": 16,
                "height": 12,
                "format": "PNG",
                "file_size_bytes": output.stat().st_size,
            },
        )


def _wait(spy):
    deadline = time.monotonic() + 5
    while spy.count() == 0 and time.monotonic() < deadline:
        QGuiApplication.processEvents()
        time.sleep(0.01)
    assert spy.count() > 0, "worker completion signal did not arrive"


def test_generation_runs_in_controller_and_stays_in_preview_until_saved(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "Czerwony tramwaj w deszczu",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
    )
    _wait(completed)

    assert len(app.run_calls) == 1
    prompt, options = app.run_calls[0]
    assert "Czerwony tramwaj w deszczu" in prompt
    assert options["interpreter_model_id"] == "Qwen3-4B"
    assert options["copy_explicit_output"] is False
    assert Path(controller.previewPath).is_file()
    assert controller.savedPath == ""
    assert controller.resultFormat == "PNG"


def test_cancel_generation_keeps_models_loaded_and_discards_partial_output(tmp_path, qt_app):
    class BlockingApplication(FakeApplication):
        def __init__(self):
            super().__init__()
            self.started = Event()
            self.finish_generation = Event()

        def generate_from_prompt(self, prompt, **kwargs):
            self.started.set()
            if not kwargs["cancellation"].wait(5):
                raise TimeoutError("generation cancellation was not requested")
            if not self.finish_generation.wait(5):
                raise TimeoutError("generation worker was not released")
            raise LemonadeRequestCancelled("generation request was interrupted")

        def unload_models(self, model_ids):
            self.unload_calls.append(tuple(model_ids))
            return {"status": "success"}

    app = BlockingApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    controller.startGeneration(
        "A lighthouse", "SD-Turbo", "Qwen3-4B", "", "", "", "", "PNG"
    )
    assert app.started.wait(2)

    controller.cancelGeneration()
    assert app.unload_calls == []
    app.finish_generation.set()

    deadline = time.monotonic() + 5
    while controller.busy and time.monotonic() < deadline:
        QGuiApplication.processEvents()
        time.sleep(0.01)

    assert controller.busy is False
    assert controller.status == "Generowanie anulowane — modele pozostają załadowane"
    assert controller.previewPath == ""
    assert app.unload_calls == []


def test_cancel_keeps_models_loaded_after_generation_worker_finishes(tmp_path, qt_app):
    class LoadRaceApplication(FakeApplication):
        def __init__(self):
            super().__init__()
            self.started = Event()
            self.continue_generation = Event()
            self.model_loaded = False

        def generate_from_prompt(self, prompt, **kwargs):
            self.started.set()
            if not kwargs["cancellation"].wait(5):
                raise TimeoutError("generation was not cancelled")
            self.model_loaded = True
            output = Path(kwargs["output_path"])
            Image.new("RGB", (16, 12), (1, 2, 3)).save(output)
            return ImageTaskResult(
                operation="generate",
                status="completed",
                adapter_id="lemonade.generate",
                model_id="SD-Turbo",
                output_path=str(output),
                details={
                    "width": 16,
                    "height": 12,
                    "format": "PNG",
                    "file_size_bytes": output.stat().st_size,
                },
            )

        def unload_models(self, model_ids):
            self.unload_calls.append(tuple(model_ids))
            if self.model_loaded:
                self.model_loaded = False
            return {"status": "success"}

    app = LoadRaceApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    controller.startGeneration(
        "A lighthouse", "SD-Turbo", "Qwen3-4B", "", "", "", "", "PNG"
    )
    assert app.started.wait(2)

    controller.cancelGeneration()

    deadline = time.monotonic() + 5
    while controller.busy and time.monotonic() < deadline:
        QGuiApplication.processEvents()
        time.sleep(0.01)

    assert controller.busy is False
    assert controller.status == "Generowanie anulowane — modele pozostają załadowane"
    assert controller.previewPath == ""
    assert app.model_loaded is True
    assert app.unload_calls == []


def test_suggested_save_file_defaults_to_pictures_folder(qt_app):
    controller = ImageAgentController(FakeApplication())
    pictures_folder = QUrl(controller.picturesFolderUrl).toLocalFile()

    suggested = Path(QUrl(controller.suggestedSaveFile("")).toLocalFile())

    assert suggested.parent == Path(pictures_folder)
    assert suggested.name == "image.png"


def test_generation_unloads_only_models_used_by_pipeline_after_completion(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse", "SD-Turbo", "Qwen3-4B", "", "", "", "", "PNG",
        "Upscale-2x", "2",
    )
    _wait(completed)

    assert app.unload_calls == [("Qwen3-4B", "SD-Turbo", "Upscale-2x")]
    assert Path(controller.previewPath).is_file()


def test_generation_replaces_existing_preview_when_generate_is_pressed(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startConvert(str(source), "PNG")
    _wait(completed)
    old_preview = Path(controller.previewPath)
    assert old_preview.is_file()

    completed = QSignalSpy(controller.previewReady)
    controller.startGeneration(
        "New image", "SD-Turbo", "Qwen3-4B", "", "", "", "", "PNG"
    )
    _wait(completed)

    assert Path(controller.previewPath).is_file()
    assert Path(controller.previewPath) != old_preview
    assert not old_preview.exists()
    assert app.unload_calls[-1] == ("Qwen3-4B", "SD-Turbo")


def test_convert_uses_structured_intent_and_save_never_overwrites(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startConvert(str(source), "WEBP")
    _wait(completed)

    assert app.intent_calls[0][0].operation.value == "convert"
    assert app.intent_calls[0][0].input_path == str(source)
    assert app.intent_calls[0][1]["copy_explicit_output"] is False
    staged = Path(controller.previewPath)
    assert staged.is_file()

    destination = tmp_path / "destination"
    destination.mkdir()
    (destination / staged.name).write_bytes(b"keep-existing")
    saved = QSignalSpy(controller.saveFinished)
    selected_path = destination / "wybrany-wynik.webp"
    controller.savePreview(str(selected_path))
    _wait(saved)

    assert (destination / staged.name).read_bytes() == b"keep-existing"
    assert Path(controller.savedPath) == selected_path
    assert selected_path.is_file()


def test_save_preview_accepts_local_file_url_from_qml(tmp_path, qt_app):
    controller = ImageAgentController(FakeApplication(), staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)
    controller.startConvert(str(source), "PNG")
    _wait(completed)

    destination_folder = tmp_path / "folder with spaces"
    destination_folder.mkdir()
    destination = destination_folder / "from-file-dialog.png"
    saved = QSignalSpy(controller.saveFinished)
    controller.savePreview(QUrl.fromLocalFile(str(destination)).toString())
    _wait(saved)

    assert destination.is_file()
    assert destination.read_bytes() == Path(controller.savedPath).read_bytes()
    assert Path(controller.savedPath) == destination


def test_save_collision_requests_confirmation_then_overwrites(tmp_path, qt_app):
    controller = ImageAgentController(FakeApplication(), staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)
    controller.startConvert(str(source), "PNG")
    _wait(completed)

    preview = Path(controller.previewPath)
    selected_path = tmp_path / "already-there.png"
    selected_path.write_bytes(b"keep-existing")
    confirmation = QSignalSpy(controller.overwriteConfirmationRequested)

    controller.savePreview(str(selected_path))

    assert Path(controller.previewPath) == preview
    assert preview.is_file()
    assert selected_path.read_bytes() == b"keep-existing"
    assert confirmation.count() == 1
    assert confirmation.at(0)[0] == str(selected_path)
    assert controller.busy is False

    original_preview = preview.read_bytes()
    saved = QSignalSpy(controller.saveFinished)
    controller.savePreview(str(selected_path), True)
    _wait(saved)

    assert selected_path.read_bytes() == original_preview
    assert Path(controller.savedPath) == selected_path
    assert Path(controller.previewPath) == selected_path


def test_start_convert_accepts_local_file_url_from_qml(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "folder with spaces" / "source image.png"
    source.parent.mkdir()
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startConvert(QUrl.fromLocalFile(str(source)).toString(), "PNG")
    _wait(completed)

    assert app.intent_calls[0][0].input_path == str(source)
    assert Path(controller.previewPath).is_file()


def test_start_upscale_accepts_local_file_url_from_qml(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "folder with spaces" / "source image.png"
    source.parent.mkdir()
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startUpscale(
        QUrl.fromLocalFile(str(source)).toString(), "Upscale-2x", 2.0
    )
    _wait(completed)

    assert app.intent_calls[0][0].input_path == str(source)
    assert Path(controller.previewPath).is_file()


def test_upscale_scale_options_follow_fixed_native_model_capability(tmp_path, qt_app):
    class FixedScaleApplication(FakeApplication):
        def upscale_models(self):
            return (
                ModelInfo(
                    "RealESRGAN-x4plus", labels=("upscaling",), downloaded=True,
                    checkpoints={"main": "amd/realesrgan-x4plus:RealESRGAN_x4plus.pth"},
                ),
            )

    controller = ImageAgentController(FixedScaleApplication(), staging_root=tmp_path)
    models_loaded = QSignalSpy(controller.modelsChanged)
    controller.refreshModels()
    _wait(models_loaded)

    assert controller.upscaleScaleOptions("RealESRGAN-x4plus", False) == ["4"]
    assert controller.upscaleScaleOptions(
        ImageAgentController.LOCAL_UPSCALE_MODEL, False
    ) == ["2", "3", "4", "8", "16", "Własny mnożnik…"]


def test_upscale_rejects_non_finite_scale_before_starting_worker(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startUpscale(str(source), "Upscale-2x", float("nan"))

    assert "skończoną liczbą" in controller.error
    assert controller.busy is False
    assert app.intent_calls == []


def test_upscale_uses_selected_model_and_factor(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startUpscale(str(source), "Upscale-2x", 2.0)
    _wait(completed)

    intent, options = app.intent_calls[0]
    assert intent.operation.value == "upscale"
    assert intent.model_id == "Upscale-2x"
    assert intent.upscale_factor == 2.0
    assert options["copy_explicit_output"] is False


def test_operation_errors_remain_visible_and_release_busy_state(tmp_path, qt_app):
    class BrokenApplication(FakeApplication):
        def execute_intent(self, intent, **kwargs):
            raise RuntimeError("model backend unavailable")

    controller = ImageAgentController(BrokenApplication(), staging_root=tmp_path)
    failed = QSignalSpy(controller.operationFailed)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startConvert(str(source), "JPEG")
    _wait(failed)

    assert "model backend unavailable" in controller.error
    assert controller.busy is False
    assert controller.previewPath == ""


def test_pending_preview_is_preserved_when_another_operation_is_requested(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startConvert(str(source), "PNG")
    _wait(completed)
    first_preview = Path(controller.previewPath)
    assert first_preview.is_file()

    controller.startConvert(str(source), "JPEG")

    assert Path(controller.previewPath) == first_preview
    assert first_preview.is_file()
    assert "zapisz lub odrzuć" in controller.error


def test_local_realesrgan_is_available_as_an_upscale_backend(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 6), (0, 0, 0)).save(source)

    controller.startUpscale(
        str(source), ImageAgentController.LOCAL_UPSCALE_MODEL, 3.0
    )
    _wait(completed)

    assert app.validation_calls == [{"resize_preset": "3x"}]
    assert controller.previewPath.endswith("-upscaled.png")
    assert Path(controller.previewPath).is_file()


def test_generation_converts_to_selected_output_format_before_preview(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "WEBP",
    )
    _wait(completed)

    assert controller.resultFormat == "WEBP"
    assert controller.previewPath.endswith(".webp")
    assert Path(controller.previewPath).is_file()


def test_generation_defaults_follow_selected_model_and_fill_empty_overrides(tmp_path, qt_app):
    class ModelDefaultsApplication(FakeApplication):
        def generation_models(self):
            return (
                ModelInfo("SD-Turbo", labels=("image",), downloaded=True,
                          recipe_options={"steps": 4, "cfg_scale": 1.0}),
                ModelInfo("SDXL-Base-1.0", labels=("image",), downloaded=True,
                          recipe_options={"steps": 20, "cfg_scale": 7.5}),
            )

    app = ModelDefaultsApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    models_loaded = QSignalSpy(controller.modelsChanged)
    controller.refreshModels()
    _wait(models_loaded)

    assert controller.generationDefaults("SD-Turbo") == {"steps": 4, "cfg_scale": 1.0}
    assert controller.generationDefaults("SDXL-Base-1.0") == {"steps": 20, "cfg_scale": 7.5}
    assert controller.generationDefaults("unknown-model") == {}

    completed = QSignalSpy(controller.previewReady)
    controller.startGeneration(
        "Czerwony tramwaj", "SDXL-Base-1.0", "Qwen3-4B", "", "", "", "", "PNG"
    )
    _wait(completed)
    overrides = app.run_calls[0][1]["overrides"]
    assert overrides["steps"] == 20
    assert overrides["cfg_scale"] == 7.5


def test_timeout_error_is_explained_in_polish_without_hiding_traceback():
    from image_agent.gui.controller import _format_worker_error
    from image_agent.lemonade import LemonadeConnectionError

    error = LemonadeConnectionError(
        "Lemonade request POST /v1/chat/completions failed: timed out"
    )
    formatted = _format_worker_error(error, "Traceback: original details")

    assert formatted.splitlines()[0].startswith("Przekroczono czas oczekiwania")
    assert "POST /v1/chat/completions" in formatted
    assert "Traceback: original details" in formatted



def test_generation_pipeline_upscales_locally_before_format_conversion(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "960",
        "600",
        "",
        "",
        "WEBP",
        ImageAgentController.LOCAL_UPSCALE_MODEL,
        "2",
    )
    _wait(completed)

    assert len(app.process_calls) == 2
    resize_source, resize_options = app.process_calls[0]
    assert Path(resize_source).name == "generated.png"
    assert resize_options["resize_preset"] == "2x"
    assert Path(resize_options["output_path"]).name == "generated-upscaled.png"
    convert_source, convert_options = app.process_calls[1]
    assert convert_source == resize_options["output_path"]
    assert convert_options["output_format"] == "WEBP"
    assert controller.previewPath.endswith(".webp")
    assert Path(controller.previewPath).is_file()


def test_generation_pipeline_uses_selected_lemonade_upscaler(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
        "Upscale-2x",
        "2",
    )
    _wait(completed)

    assert len(app.intent_calls) == 1
    intent, options = app.intent_calls[0]
    assert intent.operation.value == "upscale"
    assert intent.input_path.endswith("generated.png")
    assert intent.model_id == "Upscale-2x"
    assert intent.upscale_factor == 2.0
    assert options["copy_explicit_output"] is False
    assert controller.previewPath.endswith("-upscaled.png")


def test_generation_pipeline_zero_scale_skips_upscaler(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
        "",
        "0",
    )
    _wait(completed)

    assert app.process_calls == []
    assert app.intent_calls == []
    assert controller.previewPath.endswith("generated.png")


def test_generation_pipeline_rejects_upscale_without_model_when_enabled(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
        "",
        "2",
    )

    assert "model skalujący" in controller.error
    assert controller.busy is False
    assert app.run_calls == []



def test_generation_pipeline_stops_and_reports_upscale_failure(tmp_path, qt_app):
    class BrokenUpscalerApplication(FakeApplication):
        def process_file(self, source_path, **kwargs):
            if "resize_preset" in kwargs:
                raise RuntimeError("local upscaler failed")
            return super().process_file(source_path, **kwargs)

    app = BrokenUpscalerApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    failed = QSignalSpy(controller.operationFailed)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
        ImageAgentController.LOCAL_UPSCALE_MODEL,
        "2",
    )
    _wait(failed)

    assert "local upscaler failed" in controller.errorDetails
    assert controller.previewPath == ""
    assert controller.busy is False
    assert app.process_calls == []


def test_generation_pipeline_accepts_custom_local_upscale_multiplier(tmp_path, qt_app):
    app = FakeApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    completed = QSignalSpy(controller.previewReady)

    controller.startGeneration(
        "A lighthouse on a rocky coast",
        "SD-Turbo",
        "Qwen3-4B",
        "",
        "",
        "",
        "",
        "PNG",
        ImageAgentController.LOCAL_UPSCALE_MODEL,
        "2.5",
    )
    _wait(completed)

    assert app.process_calls[0][1]["resize_preset"] == "2.5x"
    assert controller.previewPath.endswith("generated-upscaled.png")


def test_generation_upscale_scale_options_expose_local_choices(tmp_path):
    controller = ImageAgentController(FakeApplication(), staging_root=tmp_path)

    assert controller.generationUpscaleScaleOptions(
        ImageAgentController.LOCAL_UPSCALE_MODEL
    ) == ["2", "3", "4", "8", "16", "Własny mnożnik…"]


def test_cancel_reports_failure_when_backend_does_not_confirm_cancellation(tmp_path, qt_app):
    class RefusingApplication(FakeApplication):
        def __init__(self):
            super().__init__()
            self.started = Event()

        def generate_from_prompt(self, prompt, **kwargs):
            self.started.set()
            kwargs["cancellation"].wait(5)
            raise RuntimeError("backend refused cancellation")

    app = RefusingApplication()
    controller = ImageAgentController(app, staging_root=tmp_path)
    controller.startGeneration(
        "A lighthouse", "SD-Turbo", "Qwen3-4B", "", "", "", "", "PNG"
    )
    assert app.started.wait(2)

    controller.cancelGeneration()
    deadline = time.monotonic() + 5
    while controller.busy and time.monotonic() < deadline:
        QGuiApplication.processEvents()
        time.sleep(0.01)

    assert controller.busy is False
    assert controller.status == "Anulowanie nie zostało potwierdzone"
    assert "backend refused cancellation" in controller._error
    assert app.unload_calls == []
