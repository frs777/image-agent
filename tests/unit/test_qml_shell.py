import threading
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QObject, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import (
    QQmlApplicationEngine,
    QQmlComponent,
    QQmlEngine,
    QQmlExpression,
)
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QSignalSpy

from image_agent.application import ImageTaskResult
from image_agent.gui.controller import ImageAgentController
from image_agent.gui.settings import ImageAgentSettings
from image_agent.models import ModelInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
QML_DIR = PROJECT_ROOT / "src" / "image_agent" / "gui" / "qml"


def _load_main_window(backend=None, settings=None):
    app = QGuiApplication.instance() or QGuiApplication([])
    engine = QQmlApplicationEngine()
    if backend is not None:
        engine.rootContext().setContextProperty("backend", backend)
    if settings is not None:
        engine.rootContext().setContextProperty("appSettings", settings)
    engine.rootContext().setContextProperty("appVersion", "9.8.7-test")
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    assert engine.rootObjects(), "Main.qml should load into a QML root object"
    return app, engine, engine.rootObjects()[0]


def test_window_title_and_header_use_runtime_application_version():
    _app, engine, window = _load_main_window()
    assert window.property("title") == "Image Agent — 9.8.7-test"
    version_label = _qml_value(engine, window, "header.children[0].children[1].children[1].text")
    assert version_label == "Desktop · 9.8.7-test"


def test_operation_selector_is_in_the_top_header():
    main_qml = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    header = main_qml.split("header:", 1)[1].split("\n    ColumnLayout", 1)[0]
    assert "OperationSelector" in header


def _qml_value(engine, scope, expression):
    value, is_error = QQmlExpression(engine.rootContext(), scope, expression).evaluate()
    assert not is_error, f"QML expression failed: {expression}"
    return value


def test_window_tracks_system_scheme_and_allows_manual_dark_theme():
    app, engine, window = _load_main_window()
    assert window.property("darkMode") == (
        app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    )

    theme_selector = window.findChild(QObject, "themeSelector")
    field = window.findChild(QObject, "generationSteps")
    combo = window.findChild(QObject, "imageModelSelector")
    generate_button = window.findChild(QObject, "generateButton")
    assert theme_selector is not None
    assert field is not None
    assert combo is not None
    assert generate_button is not None
    assert theme_selector.property("count") == 3

    window.setProperty("themeMode", 2)
    app.processEvents()
    assert window.property("darkMode") is True
    assert _qml_value(engine, field, "background.color").name() == "#171b23"
    assert _qml_value(engine, combo, "background.color").value() < 128
    assert _qml_value(engine, generate_button, "background.color").value() < 128

    window.setProperty("themeMode", 1)
    app.processEvents()
    assert window.property("darkMode") is False
    assert _qml_value(engine, field, "background.color").name() == "#fbfcfd"
    assert theme_selector.property("currentIndex") == 1
    assert app.styleHints().colorSchemeChanged is not None
    assert engine.rootObjects()


def test_theme_aware_combo_boxes_use_shared_colors(tmp_path):
    selectors_by_operation = {
        "generate": (
            "languageSelector",
            "themeSelector",
            "imageModelSelector",
            "interpreterModelSelector",
            "generationSizeSelector",
            "outputFormatSelector",
            "generationUpscaleModelSelector",
            "generationUpscaleScaleSelector",
        ),
        "upscale": ("upscaleModelSelector", "upscaleScaleSelector"),
        "convert": ("convertFormatSelector",),
    }
    for theme_mode, field_color, popup_color in (
        (1, "#f3f5f8", "#f7f8fa"),
        (2, "#252b36", "#20242d"),
    ):
        for operation, object_names in selectors_by_operation.items():
            settings = ImageAgentSettings(
                str(tmp_path / f"{operation}-{theme_mode}.ini")
            )
            settings.setThemeMode(theme_mode)
            app, engine, window = _load_main_window(settings=settings)
            window.setProperty("selectedOperation", operation)
            app.processEvents()
            for object_name in object_names:
                combo = window.findChild(QObject, object_name)
                assert combo is not None, f"Missing ComboBox: {object_name}"
                background = _qml_value(engine, combo, "background.color")
                assert background.name() == field_color, (
                    f"{object_name} should use the shared theme background, "
                    f"not {background.name()}"
                )
                popup_background = _qml_value(engine, combo, "popup.background.color")
                assert popup_background.name() == popup_color, (
                    f"{object_name} popup should use the shared theme background, "
                    f"not {popup_background.name()}"
                )


def test_theme_preference_is_persisted_and_restored(tmp_path):
    settings = ImageAgentSettings(str(tmp_path / "image-agent.ini"))
    _app, engine, window = _load_main_window(settings=settings)
    theme_selector = window.findChild(QObject, "themeSelector")
    assert theme_selector is not None

    theme_selector.activated.emit(2)
    QGuiApplication.processEvents()
    assert settings.themeMode == 2
    assert window.property("darkMode") is True

    _app2, engine2, restored_window = _load_main_window(settings=settings)
    assert restored_window.property("themeMode") == 2
    assert restored_window.property("darkMode") is True
    assert engine.rootObjects()
    assert engine2.rootObjects()


def test_error_details_open_in_a_separate_top_level_window(tmp_path):
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    backend._handle_failure("ValueError: test failure\nTraceback: full details")
    app, engine, window = _load_main_window(backend)

    button = window.findChild(QObject, "errorDetailsButton")
    assert button is not None
    button.click()
    app.processEvents()

    details = window.findChild(QObject, "errorDetailsWindow")
    if details is None:
        details = next(
            (item for item in engine.rootObjects() if item.objectName() == "errorDetailsWindow"),
            None,
        )
    assert details is not None
    assert isinstance(details, QQuickWindow)
    assert details is not window
    assert details.property("visible") is True
    assert details.property("modality") == Qt.NonModal
    assert details.property("title") == "Szczegóły błędu"
    text_area = details.findChild(QObject, "errorDetailsTextArea")
    assert text_area is not None
    assert "Traceback: full details" in text_area.property("text")
    assert engine.rootObjects()


def test_save_result_uses_a_save_file_dialog_and_explicit_overwrite_confirmation():
    preview_qml = (QML_DIR / "ImagePreview.qml").read_text(encoding="utf-8")
    assert "fileMode: FileDialog.SaveFile" in preview_qml
    assert "options: FileDialog.DontConfirmOverwrite" in preview_qml
    assert "savePreview(saveDialog.selectedFile.toString(), false)" in preview_qml
    assert "onOverwriteConfirmationRequested" in preview_qml
    assert "standardButtons: Dialog.Yes | Dialog.No" in preview_qml
    assert "savePreview(root.pendingOverwritePath, true)" in preview_qml
    assert 'objectName: "previewSaveFileDialog"' in preview_qml


def test_overwrite_dialog_loads_without_implicit_width_binding_loop():
    messages = []

    def capture_qml_warnings(_message_type, _context, message):
        if "Binding loop detected" in message:
            messages.append(message)

    previous_handler = qInstallMessageHandler(capture_qml_warnings)
    try:
        app, engine, window = _load_main_window()
        app.processEvents()
        assert window.findChild(QObject, "imagePreview") is not None
        assert engine.rootObjects()
    finally:
        qInstallMessageHandler(previous_handler)

    assert messages == []


def test_preview_metadata_includes_file_size():
    preview_qml = (QML_DIR / "ImagePreview.qml").read_text(encoding="utf-8")
    assert "Rozmiar" in preview_qml
    assert "Size" in preview_qml


def test_generation_panel_disables_horizontal_scroll_and_reserves_vertical_gutter():
    _app, _engine, window = _load_main_window()
    panel = window.findChild(QObject, "generationPanel")
    assert panel is not None
    horizontal_bar = panel.findChild(QObject, "generationHorizontalScrollBar")
    vertical_bar = panel.findChild(QObject, "generationVerticalScrollBar")
    assert horizontal_bar is not None
    assert vertical_bar is not None
    panel_qml = (QML_DIR / "GenerationPanel.qml").read_text(encoding="utf-8")
    assert "policy: ScrollBar.AlwaysOff" in panel_qml
    assert panel.property("rightPadding") >= vertical_bar.property("width")
    assert panel.property("availableWidth") <= (
        panel.property("width") - vertical_bar.property("width")
    )


def test_upscale_and_convert_have_independent_native_source_file_dialogs():
    expected = {
        "UpscalePanel.qml": "upscaleSourceFileDialog",
        "ConvertPanel.qml": "convertSourceFileDialog",
    }
    for panel_name, dialog_name in expected.items():
        panel_qml = (QML_DIR / panel_name).read_text(encoding="utf-8")
        assert "FileDialog {" in panel_qml
        assert f'objectName: "{dialog_name}"' in panel_qml
        assert "fileMode: FileDialog.OpenFile" in panel_qml
        assert "currentFolder:" in panel_qml
        assert "sourceDialog.selectedFile.toString()" in panel_qml
        assert "nameFilters:" in panel_qml
        assert "ImageOpenDialog" not in panel_qml


def test_source_file_dialogs_start_in_screenshots_folder_and_filter_image_formats():
    expected_folder = "file:///home/frs/Obrazy/Zrzuty%20ekranu"
    for panel_name in ("UpscalePanel.qml", "ConvertPanel.qml"):
        panel_qml = (QML_DIR / panel_name).read_text(encoding="utf-8")
        assert expected_folder in panel_qml
        assert "*.png" in panel_qml
        assert "*.PNG" in panel_qml
        assert "*.jpg" in panel_qml
        assert "*.webp" in panel_qml
        assert "Wszystkie pliki (*)" in panel_qml


def test_preview_and_operation_panels_load_without_qml_errors():
    _app, engine, window = _load_main_window()
    assert window is not None
    assert engine.rootObjects()


def test_source_file_dialogs_pass_selected_local_file_url_to_panel(tmp_path):
    app, engine, window = _load_main_window()
    source = tmp_path / "folder with spaces" / "source image.png"
    source.parent.mkdir()
    Image.new("RGB", (8, 6), (12, 34, 56)).save(source)
    source_url = QUrl.fromLocalFile(str(source)).toString()

    for operation, panel_name, dialog_name in (
        ("upscale", "upscalePanel", "upscaleSourceFileDialog"),
        ("convert", "convertPanel", "convertSourceFileDialog"),
    ):
        window.setProperty("selectedOperation", operation)
        app.processEvents()
        panel = window.findChild(QObject, panel_name)
        dialog = window.findChild(QObject, dialog_name)
        assert panel is not None
        assert dialog is not None
        assert dialog.setProperty("selectedFile", QUrl.fromLocalFile(str(source)))
        dialog.open()
        app.processEvents()
        dialog.accept()
        app.processEvents()
        assert panel.property("sourcePath") == source_url

    assert engine.rootObjects()


def test_upscale_and_convert_tabs_load_their_own_source_dialog():
    app, engine, window = _load_main_window()

    window.setProperty("selectedOperation", "upscale")
    app.processEvents()
    upscale_dialog = window.findChild(QObject, "upscaleSourceFileDialog")
    assert upscale_dialog is not None
    upscale_dialog_name = upscale_dialog.objectName()
    upscale_folder = upscale_dialog.property("currentFolder")
    assert isinstance(upscale_folder, QUrl)
    assert upscale_folder.toLocalFile() == "/home/frs/Obrazy/Zrzuty ekranu"

    window.setProperty("selectedOperation", "convert")
    app.processEvents()
    convert_dialog = window.findChild(QObject, "convertSourceFileDialog")
    assert convert_dialog is not None
    assert convert_dialog.objectName() != upscale_dialog_name
    convert_folder = convert_dialog.property("currentFolder")
    assert isinstance(convert_folder, QUrl)
    assert convert_folder.toLocalFile() == "/home/frs/Obrazy/Zrzuty ekranu"
    assert engine.rootObjects()


class QmlFakeApplication:
    def unload_models(self, model_ids):
        return {"status": "success", "models": list(model_ids)}

    def generation_models(self):
        return (ModelInfo("SD-Turbo", labels=("image",), downloaded=True),)

    def interpreter_models(self):
        return (ModelInfo("Qwen3-4B", labels=("chat",), downloaded=True),)

    def upscale_models(self):
        return ()

    def generate_from_prompt(self, prompt, **kwargs):
        return self.run(
            "Generate an image from this prompt: " + prompt,
            overrides={"output_path": kwargs["output_path"]},
        )

    def run(self, prompt, **kwargs):
        output = Path(kwargs["overrides"]["output_path"])
        output.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (20, 10), (40, 50, 60)).save(output)
        return ImageTaskResult(
            operation="generate",
            status="completed",
            adapter_id="lemonade.generate",
            model_id="SD-Turbo",
            output_path=str(output),
            details={
                "width": 20,
                "height": 10,
                "format": "PNG",
                "file_size_bytes": output.stat().st_size,
            },
        )


def test_generation_cancel_button_is_always_visible_in_window_header_while_busy():
    backend = ImageAgentController(QmlFakeApplication())
    app, _engine, window = _load_main_window(backend)
    panel = window.findChild(QObject, "generationPanel")
    assert panel is not None
    cancel_button = panel.findChild(QObject, "cancelGenerationButton")
    generate_button = panel.findChild(QObject, "generateButton")
    assert cancel_button is not None
    assert generate_button is not None

    main_qml = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    header_qml = main_qml.split("header:", 1)[1].split("\n    ColumnLayout", 1)[0]
    panel_qml = (QML_DIR / "GenerationPanel.qml").read_text(encoding="utf-8")
    action_row = panel_qml.split('objectName: "generationActionRow"', 1)[1]
    assert 'objectName: "cancelGenerationButton"' not in header_qml
    assert 'objectName: "cancelGenerationButton"' in action_row
    assert 'objectName: "generateButton"' in action_row
    assert '"Anuluj"' in action_row and '"Cancel"' in action_row

    backend._generation_active = True
    backend._generation_model_ids = ("SD-Turbo",)
    backend._set_busy(True)
    app.processEvents()

    assert cancel_button.parent().objectName() == "generationActionRow"
    assert generate_button.parent().objectName() == "generationActionRow"
    assert cancel_button.property("visible") is True
    assert cancel_button.property("enabled") is True

    cancel_button.click()
    app.processEvents()
    assert backend.cancelRequested is True
    assert cancel_button.property("enabled") is False


def test_generation_cancel_button_has_visible_geometry_during_real_generation(tmp_path):
    class BlockingGenerationApplication(QmlFakeApplication):
        def __init__(self):
            self.generation_started = threading.Event()
            self.release_generation = threading.Event()

        def generate_from_prompt(self, prompt, **kwargs):
            self.generation_started.set()
            if not self.release_generation.wait(timeout=5):
                raise TimeoutError("Test did not release generation worker")
            return super().generate_from_prompt(prompt, **kwargs)

    application = BlockingGenerationApplication()
    backend = ImageAgentController(application, staging_root=tmp_path)
    app = QGuiApplication.instance() or QGuiApplication([])
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1

    _app, engine, window = _load_main_window(backend)
    window.setProperty("width", 1120)
    app.processEvents()
    panel = window.findChild(QObject, "generationPanel")
    assert panel is not None
    cancel_button = panel.findChild(QObject, "cancelGenerationButton")
    generate_button = panel.findChild(QObject, "generateButton")
    assert cancel_button is not None
    assert generate_button is not None
    assert cancel_button.parent().objectName() == "generationActionRow"
    assert generate_button.parent().objectName() == "generationActionRow"
    completed = QSignalSpy(backend.previewReady)

    try:
        backend.startGeneration(
            "A red tram in the rain", "SD-Turbo", "Qwen3-4B",
            "", "", "", "", "PNG", "", "0",
        )
        assert application.generation_started.wait(timeout=5)
        app.processEvents()

        assert backend.generationActive is True
        assert backend.busy is True
        assert cancel_button.property("visible") is True
        assert cancel_button.property("width") > 0
        assert cancel_button.property("height") > 0
        for _ in range(5):
            app.processEvents()
            time.sleep(0.01)
        assert cancel_button.property("y") == generate_button.property("y")
        assert cancel_button.property("x") >= (
            generate_button.property("x") + generate_button.property("width")
        )
        assert cancel_button.property("enabled") is True
    finally:
        application.release_generation.set()
        deadline = time.monotonic() + 5
        while completed.count() == 0 and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)

    assert completed.count() == 1
    assert engine.rootObjects()


def test_preview_save_dialog_defaults_to_pictures_folder(tmp_path):
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    _app, _engine, window = _load_main_window(backend)
    dialog = window.findChild(QObject, "previewSaveFileDialog")
    assert dialog is not None
    current_folder = dialog.property("currentFolder")
    assert isinstance(current_folder, QUrl)
    assert current_folder == QUrl(backend.picturesFolderUrl)


def test_qml_generate_button_calls_backend_and_shows_preview(tmp_path):
    app = QGuiApplication.instance() or QGuiApplication([])
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1
    completed = QSignalSpy(backend.previewReady)
    app, engine, window = _load_main_window(backend)

    prompt = window.findChild(QObject, "generationPrompt")
    button = window.findChild(QObject, "generateButton")
    assert prompt is not None
    assert button is not None
    prompt.setProperty("text", "Czerwony tramwaj w deszczu")
    button.click()

    deadline = time.monotonic() + 5
    while completed.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)

    assert completed.count() == 1
    assert backend.iconUrl.endswith("image-agent.svg")
    assert Path(backend.previewPath).is_file()
    preview_panel = window.findChild(QObject, "imagePreview")
    assert preview_panel is not None
    deadline = time.monotonic() + 5
    while not preview_panel.property("previewImageReady") and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert preview_panel.property("previewImageReady") is True
    assert backend.resultDimensions == "20 × 10"
    assert backend.resultFormat == "PNG"
    assert backend.resultFileSize
    assert engine.rootObjects()

def test_generation_format_selector_uses_backend_graphic_format_catalog(tmp_path):
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    _app, _engine, window = _load_main_window(backend)
    selector = window.findChild(QObject, "outputFormatSelector")
    assert selector is not None
    assert selector.property("count") >= 9
    values = list(selector.property("model"))
    assert "AVIF" in values
    assert "TIFF" in values
    assert "PDF" not in values
    filters = list(backend.outputFormatFilters)
    assert "WEBP (*.webp)" in filters
    assert len(filters) == len(values)

def test_convert_format_selector_uses_same_graphic_format_catalog(tmp_path):
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    _app, _engine, window = _load_main_window(backend)
    window.setProperty("selectedOperation", "convert")
    _app.processEvents()
    convert_selector = window.findChild(QObject, "convertFormatSelector")
    assert convert_selector is not None
    assert convert_selector.property("count") >= 9
    assert "AVIF" in list(convert_selector.property("model"))
    assert "PDF" not in list(convert_selector.property("model"))


def test_upscale_panel_offers_only_native_factor_for_realesrgan_x4plus(tmp_path):
    class FixedScaleQmlApplication(QmlFakeApplication):
        def upscale_models(self):
            return (
                ModelInfo(
                    "RealESRGAN-x4plus", labels=("upscaling",), downloaded=True,
                    checkpoints={"main": "amd/realesrgan-x4plus:RealESRGAN_x4plus.pth"},
                ),
            )

    app = QGuiApplication.instance() or QGuiApplication([])
    backend = ImageAgentController(FixedScaleQmlApplication(), staging_root=tmp_path)
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1

    _app, engine, window = _load_main_window(backend)
    window.setProperty("selectedOperation", "upscale")
    app.processEvents()
    model_selector = window.findChild(QObject, "upscaleModelSelector")
    scale_selector = window.findChild(QObject, "upscaleScaleSelector")
    assert model_selector is not None
    assert scale_selector is not None
    assert model_selector.property("currentText") == "RealESRGAN-x4plus"
    assert list(scale_selector.property("model")) == ["4"]
    assert scale_selector.property("currentText") == "4"
    assert engine.rootObjects()


def test_generation_parameter_fields_follow_selected_model_defaults():
    qt_app = QGuiApplication.instance() or QGuiApplication([])
    class ModelDefaultsApplication(QmlFakeApplication):
        def generation_models(self):
            return (
                ModelInfo("SD-Turbo", labels=("image",), downloaded=True,
                          recipe_options={"steps": 4, "cfg_scale": 1.0}),
                ModelInfo("SDXL-Base-1.0", labels=("image",), downloaded=True,
                          recipe_options={"steps": 20, "cfg_scale": 7.5}),
            )

    backend = ImageAgentController(ModelDefaultsApplication())
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1

    _app, _engine, window = _load_main_window(backend)
    qt_app.processEvents()
    model_selector = window.findChild(QObject, "imageModelSelector")
    steps = window.findChild(QObject, "generationSteps")
    cfg = window.findChild(QObject, "generationCfgScale")
    assert model_selector is not None
    assert steps is not None
    assert cfg is not None
    assert steps.property("text") == "4"
    assert cfg.property("text") == "1"

    model_selector.setProperty("currentIndex", 1)
    qt_app.processEvents()
    assert steps.property("text") == "20"
    assert cfg.property("text") == "7.5"


def test_generation_size_presets_include_480_by_300():
    panel_qml = (QML_DIR / "GenerationPanel.qml").read_text(encoding="utf-8")
    assert '"480 × 300"' in panel_qml
    assert 'width = "480"; height = "300"' in panel_qml


def test_save_dialog_acceptance_saves_to_the_selected_local_file(tmp_path):
    app = QGuiApplication.instance() or QGuiApplication([])
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    preview = tmp_path / "preview.png"
    Image.new("RGB", (12, 8), (12, 34, 56)).save(preview)
    backend._preview_path = str(preview)
    backend._preview_url = QUrl.fromLocalFile(str(preview)).toString()
    backend._result_format = "WEBP"
    backend.previewChanged.emit()
    backend.metadataChanged.emit()

    _app, engine, window = _load_main_window(backend)
    dialog = window.findChild(QObject, "previewSaveFileDialog")
    assert dialog is not None
    destination_folder = tmp_path / "folder with spaces"
    destination_folder.mkdir()
    destination = destination_folder / "preview.webp"
    previous_format_path = destination_folder / "previous-result.png"
    assert dialog.setProperty("currentFolder", QUrl.fromLocalFile(str(destination_folder)))
    assert dialog.setProperty("selectedFile", QUrl.fromLocalFile(str(previous_format_path)))

    saved = QSignalSpy(backend.saveFinished)
    save_button = window.findChild(QObject, "saveResultButton")
    assert save_button is not None
    save_button.click()
    app.processEvents()
    assert dialog.property("defaultSuffix") == "webp"
    assert _qml_value(engine, dialog, "selectedNameFilter.index") == 2
    suggested = dialog.property("selectedFile")
    assert isinstance(suggested, QUrl)
    assert suggested.toLocalFile() == str(destination)
    dialog.accept()
    deadline = time.monotonic() + 5
    while saved.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)

    assert saved.count() == 1
    assert destination.read_bytes() == preview.read_bytes()
    assert backend.savedPath == str(destination)

    next_preview = tmp_path / "next-result.png"
    Image.new("RGB", (12, 8), (56, 34, 12)).save(next_preview)
    backend._preview_path = str(next_preview)
    backend._preview_url = QUrl.fromLocalFile(str(next_preview)).toString()
    backend._result_format = "PNG"
    backend.metadataChanged.emit()
    backend.previewChanged.emit()
    assert dialog.setProperty("selectedFile", QUrl.fromLocalFile(str(destination)))
    save_button.click()
    app.processEvents()
    assert dialog.property("defaultSuffix") == "png"
    assert _qml_value(engine, dialog, "selectedNameFilter.index") == 0
    suggested = dialog.property("selectedFile")
    assert isinstance(suggested, QUrl)
    assert suggested.toLocalFile() == str(destination_folder / "next-result.png")
    assert engine.rootObjects()


def test_interpreter_selector_prefers_qwen25_15b_when_available(tmp_path):
    class PreferredInterpreterApplication(QmlFakeApplication):
        def interpreter_models(self):
            return (
                ModelInfo("Qwen3-4B", labels=("chat",), downloaded=True),
                ModelInfo("Qwen2.5-1.5B", labels=("chat",), downloaded=True),
            )

    app = QGuiApplication.instance() or QGuiApplication([])
    backend = ImageAgentController(PreferredInterpreterApplication(), staging_root=tmp_path)
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1

    _app, engine, window = _load_main_window(backend)
    selector = window.findChild(QObject, "interpreterModelSelector")
    assert selector is not None
    assert selector.property("currentText") == "Qwen2.5-1.5B"
    assert engine.rootObjects()


def test_interpreter_selector_shows_qwen25_recommendation_when_unavailable(tmp_path):
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    _app, engine, window = _load_main_window(backend)
    selector = window.findChild(QObject, "interpreterModelSelector")
    recommendation = window.findChild(QObject, "interpreterModelRecommendation")
    assert selector is not None
    assert recommendation is not None
    assert recommendation.property("visible") is True
    assert "Qwen2.5-1.5B" in recommendation.property("text")
    assert engine.rootObjects()


def test_themed_combo_box_renders_delegate_text_in_both_themes():
    app = QGuiApplication.instance() or QGuiApplication([])
    qml_directory = QML_DIR.as_posix()
    warnings = []

    def capture_qml_warnings(_message_type, _context, message):
        if "ThemedComboBox.qml" in message:
            warnings.append(message)

    previous_handler = qInstallMessageHandler(capture_qml_warnings)
    try:
        for dark_mode in (False, True):
            engine = QQmlEngine()
            component = QQmlComponent(engine)
            source = f'''\n                import QtQuick\n                import QtQuick.Controls\n                import "file:///{qml_directory}"\n                ApplicationWindow {{\n                    visible: true\n                    width: 420\n                    height: 320\n                    ThemedComboBox {{\n                        objectName: "testedCombo"\n                        width: 300\n                        darkMode: {str(dark_mode).lower()}\n                        model: ["alpha-model", "beta-model"]\n                        Component.onCompleted: popup.open()\n                    }}\n                }}\n            '''
            component.setData(source.encode("utf-8"), QUrl())
            window = component.create()
            assert window is not None, [error.toString() for error in component.errors()]
            for _ in range(10):
                app.processEvents()
            combo = window.findChild(QObject, "testedCombo")
            assert combo is not None
            assert combo.property("count") == 2
            list_view = next(
                child for child in combo.findChildren(QObject)
                if child.metaObject().className() == "QQuickListView"
            )
            assert list_view.property("count") == 2
            window.close()
            engine.deleteLater()
            app.processEvents()
    finally:
        qInstallMessageHandler(previous_handler)

    assert warnings == [], "ComboBox delegates failed to resolve model text: " + repr(warnings)


def test_generation_size_presets_include_960_by_600():
    panel_qml = (QML_DIR / "GenerationPanel.qml").read_text(encoding="utf-8")
    assert '"960 × 600"' in panel_qml
    assert 'width = "960"; height = "600"' in panel_qml


def test_generation_size_selector_displays_960_by_600_before_custom_size():
    _app, engine, window = _load_main_window()
    selector = window.findChild(QObject, "generationSizeSelector")
    assert selector is not None
    values = list(selector.property("model"))
    assert values.index("960 × 600") + 1 == values.index("Własny rozmiar…")
    assert selector.property("count") == 7
    assert engine.rootObjects()



def test_generation_upscale_controls_default_to_disabled_and_local_model(tmp_path):
    app = QGuiApplication.instance() or QGuiApplication([])
    backend = ImageAgentController(QmlFakeApplication(), staging_root=tmp_path)
    models_loaded = QSignalSpy(backend.modelsChanged)
    backend.refreshModels()
    deadline = time.monotonic() + 5
    while models_loaded.count() == 0 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert models_loaded.count() == 1

    _app, engine, window = _load_main_window(backend)
    model_selector = window.findChild(QObject, "generationUpscaleModelSelector")
    scale_selector = window.findChild(QObject, "generationUpscaleScaleSelector")
    custom_scale = window.findChild(QObject, "generationCustomUpscaleScale")

    assert model_selector is not None
    assert scale_selector is not None
    assert custom_scale is not None
    assert model_selector.property("currentText") == ImageAgentController.LOCAL_UPSCALE_MODEL
    assert scale_selector.property("currentText") == "0×"
    assert custom_scale.property("visible") is False
    assert engine.rootObjects()
