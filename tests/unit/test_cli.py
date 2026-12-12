import json

import pytest

from image_agent.application import ImageTaskResult
from image_agent.cli import main


class FakeApplication:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def run(self, request, dry_run=False):
        self.calls.append((request, dry_run))
        if self.error:
            raise self.error
        return self.result


def test_cli_emits_json_result_to_stdout(monkeypatch, capsys):
    result = ImageTaskResult(
        operation="inspect",
        status="completed",
        adapter_id="local.inspect",
        model_id=None,
        output_path=None,
        details={"width": 20, "height": 10},
    )
    app = FakeApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["--request", "Sprawdź /tmp/a.png", "--json"])

    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)["details"] == {"width": 20, "height": 10}
    assert captured.err == ""
    assert app.calls == [("Sprawdź /tmp/a.png", False)]


def test_cli_dry_run_sets_flag_and_prints_route(monkeypatch, capsys):
    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path=None,
        details={},
        missing_fields=["output_path"],
    )
    app = FakeApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["--request", "Wygeneruj ptaka", "--dry-run"])

    captured = capsys.readouterr()
    assert code == 0
    assert "lemonade.generate" in captured.out
    assert "output_path" in captured.out
    assert app.calls == [("Wygeneruj ptaka", True)]


def test_cli_reports_errors_to_stderr_with_nonzero_code(monkeypatch, capsys):
    app = FakeApplication(error=RuntimeError("Lemonade offline"))
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["--request", "Wygeneruj obraz"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "Lemonade offline" in captured.err


def test_cli_json_error_is_valid_json_on_stderr(monkeypatch, capsys):
    app = FakeApplication(error=ValueError("bad intent"))
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["--request", "x", "--json"])

    captured = capsys.readouterr()
    assert code == 2
    assert json.loads(captured.err)["error"] == "bad intent"


def test_cli_requires_request_argument(capsys):
    with pytest.raises(SystemExit) as caught:
        main([])

    assert caught.value.code == 2


def test_cli_accepts_natural_language_as_positional_argument(monkeypatch, capsys):
    result = ImageTaskResult(
        operation="inspect",
        status="completed",
        adapter_id="local.inspect",
        model_id=None,
        output_path=None,
        details={"width": 20, "height": 10},
    )
    app = FakeApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["Przeskaluj obraz /tmp/a.png do 512x512"])

    captured = capsys.readouterr()
    assert code == 0
    assert "Completed: inspect" in captured.out
    assert app.calls == [("Przeskaluj obraz /tmp/a.png do 512x512", False)]


def test_cli_reads_natural_language_from_stdin_when_no_argument_is_given(
    monkeypatch, capsys
):
    import io

    result = ImageTaskResult(
        operation="inspect",
        status="completed",
        adapter_id="local.inspect",
        model_id=None,
        output_path=None,
        details={"width": 20, "height": 10},
    )
    app = FakeApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", io.StringIO("Sprawdź obraz /tmp/a.png\n"))

    code = main([])

    assert code == 0
    assert app.calls == [("Sprawdź obraz /tmp/a.png", False)]


def test_cli_forwards_generation_options_to_application(monkeypatch, capsys, tmp_path):
    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SDXL-Turbo",
        output_path=str(tmp_path / "out.png"),
        details={},
    )

    class OptionsApplication(FakeApplication):
        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return self.result

    app = OptionsApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    code = main(
        [
            "Wygeneruj statek kosmiczny",
            "--model",
            "SDXL-Turbo",
            "--width",
            "768",
            "--height",
            "512",
            "--steps",
            "4",
            "--seed",
            "123",
            "--output",
            str(tmp_path / "out.png"),
            "--dry-run",
        ]
    )

    assert code == 0
    assert app.calls == [
        (
            "Wygeneruj statek kosmiczny",
            True,
            {
                "model_id": "SDXL-Turbo",
                "width": 768,
                "height": 512,
                "steps": 4,
                "seed": 123,
                "output_path": str(tmp_path / "out.png"),
            },
        )
    ]


def test_cli_temporary_output_without_explicit_path_uses_request_scoped_tmp_dir(
    monkeypatch, capsys
):
    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path="/tmp/image-agent-task-123/generated.png",
        details={},
    )

    class TemporaryApplication(FakeApplication):
        def run(self, request, dry_run=False, *, overrides=None, copy_explicit_output=True, temporary_output_dir=None):
            self.calls.append((request, dry_run, overrides, copy_explicit_output, temporary_output_dir))
            return self.result

    app = TemporaryApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main([
        "Wygeneruj ptaka", "--temporary-output", "--request-id", "task-123", "--json", "--dry-run"
    ])

    assert code == 0
    assert app.calls == [(
        "Wygeneruj ptaka", True, None, False, "/tmp/image-agent-task-123"
    )]


def test_cli_requires_width_and_height_together(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["Wygeneruj obraz", "--width", "512"])
    assert caught.value.code == 2


def test_cli_returns_selection_status_without_blocking_noninteractive(
    monkeypatch, capsys
):
    result = ImageTaskResult(
        operation="generate",
        status="needs_selection",
        adapter_id="lemonade.generate",
        model_id=None,
        output_path="/tmp/generated.png",
        details={},
        available_models=["SD-Turbo", "SDXL-Turbo"],
    )
    app = FakeApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["Wygeneruj krajobraz", "--json"])

    captured = capsys.readouterr()
    assert code == 3
    assert json.loads(captured.out)["status"] == "needs_selection"
    assert json.loads(captured.out)["available_models"] == ["SD-Turbo", "SDXL-Turbo"]


def test_cli_prompts_for_model_only_in_interactive_human_mode(monkeypatch, capsys):
    first = ImageTaskResult(
        operation="generate",
        status="needs_selection",
        adapter_id="lemonade.generate",
        model_id=None,
        output_path="/tmp/generated.png",
        details={},
        available_models=["SD-Turbo", "SDXL-Turbo"],
    )
    second = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SDXL-Turbo",
        output_path="/tmp/generated.png",
        details={},
    )

    class InteractiveApplication:
        def __init__(self):
            self.calls = []

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return first if len(self.calls) == 1 else second

    app = InteractiveApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _prompt: "2")

    code = main(["Wygeneruj krajobraz", "--dry-run"])

    assert code == 0
    assert app.calls == [
        ("Wygeneruj krajobraz", True, None),
        ("Wygeneruj krajobraz", True, {"model_id": "SDXL-Turbo"}),
    ]


def test_cli_starts_generation_wizard_when_run_without_arguments(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate",
                status="dry_run",
                adapter_id="lemonade.generate",
                model_id="SD-Turbo",
                output_path="/tmp/generated.png",
            )

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "", "Wygeneruj ptaka", "t"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    code = main([])

    assert code == 0
    assert app.calls == [
        (
            "Wygeneruj ptaka",
            False,
            {"model_id": "SD-Turbo", "width": 512, "height": 512},
        )
    ]


def test_interactive_wizard_uses_model_and_parameter_defaults_then_prompt_last(
    monkeypatch, capsys
):
    from image_agent.models import ModelInfo

    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path="/tmp/generated.png",
        details={"intent": {"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0}},
    )

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={
                        "width": 512,
                        "height": 512,
                        "steps": 4,
                        "cfg_scale": 1.0,
                    },
                ),
                ModelInfo(
                    id="SDXL-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={
                        "width": 512,
                        "height": 512,
                        "steps": 4,
                        "cfg_scale": 1.0,
                    },
                ),
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return result

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "", "", "", "", "A geometryczny ptak", "t"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main([])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Język / Language [1]: ",
        "Wybierz model LLM [1]: ",
        "Model [3]: ",
        "Szerokość [512]: ",
        "Wysokość [512]: ",
        "Liczba kroków [4]: ",
        "CFG Scale [1.0]: ",
        "Skalowanie [0]: ",
        "Prompt: ",
        "Czy rozpocząć generowanie? [t/N]: ",
    ]
    assert app.calls == [
        (
            "A geometryczny ptak",
            False,
            {
                "model_id": "SD-Turbo",
                "width": 512,
                "height": 512,
                "steps": 4,
                "cfg_scale": 1.0,
            },
        )
    ]
    assert "3. auto" in captured.out


def test_format_only_wizard_skips_scaling_and_asks_format_then_source(monkeypatch):
    from image_agent.cli import _interactive_file_wizard
    from image_agent.image_ops import available_image_output_formats

    class ProcessingApplication:
        def __init__(self):
            self.calls = []

        def process_file(self, source, **kwargs):
            self.calls.append((source, kwargs))
            return ImageTaskResult(
                operation="postprocess", status="completed",
                adapter_id="local.postprocess", model_id=None,
                output_path="/tmp/source.webp",
            )

    app = ProcessingApplication()
    answers = iter(["3", "/tmp/source.png", "t"])
    prompts = []
    monkeypatch.setattr("builtins.input", lambda prompt: (prompts.append(prompt), next(answers))[1])

    result = _interactive_file_wizard(
        app, resize_value=None, format_value="__interactive__",
        dry_run=False, lang="PL",
    )

    assert result.status == "completed"
    assert prompts == ["Format [numer]: ", "Plik źródłowy: ", "Czy potwierdzasz wykonanie z powyższymi parametrami? [t/N]: "]
    expected = {
        "resize_preset": None, "resize_dimensions": None,
        "output_format": available_image_output_formats()[2],
        "denoise_strength": 0.5,
    }
    assert app.calls == [
        ("/tmp/source.png", {**expected, "dry_run": True}),
        ("/tmp/source.png", expected),
    ]


def test_zero_x_does_not_skip_explicit_output_format(monkeypatch):
    from image_agent.cli import _interactive_file_wizard

    class ProcessingApplication:
        def __init__(self):
            self.calls = []

        def process_file(self, source, **kwargs):
            self.calls.append((source, kwargs))
            return ImageTaskResult(
                operation="postprocess", status="completed",
                adapter_id="local.postprocess", model_id=None,
                output_path="/tmp/source.webp",
            )

    app = ProcessingApplication()
    answers = iter(["0", "/tmp/source.png", "t"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    result = _interactive_file_wizard(
        app, resize_value="__interactive__", format_value="WEBP",
        dry_run=False, lang="PL",
    )

    assert result.status == "completed"
    assert app.calls[0][1]["resize_preset"] is None
    assert app.calls[0][1]["output_format"] == "WEBP"


def test_interactive_generation_zero_x_keeps_generated_image_unscaled(monkeypatch, capsys):
    from image_agent.cli import _interactive_generation_wizard
    from image_agent.models import ModelInfo

    generated = ImageTaskResult(
        operation="generate", status="completed", adapter_id="lemonade.generate",
        model_id="SD-Turbo", output_path="/tmp/generated.png",
    )

    class GenerationApplication:
        def __init__(self):
            self.run_calls = []
            self.processing_calls = []

        def generation_models(self):
            return [ModelInfo(
                id="SD-Turbo", labels=("image",), downloaded=True,
                recipe_options={"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0},
            )]

        def run(self, request, dry_run=False, *, overrides=None):
            self.run_calls.append((request, dry_run, overrides))
            return generated

        def validate_processing(self, **kwargs):
            pytest.fail("0x must not validate or prepare post-processing")

        def process_file(self, *args, **kwargs):
            self.processing_calls.append((args, kwargs))
            pytest.fail("0x must not post-process the generated image")

    app = GenerationApplication()
    answers = iter(["", "", "", "", "0", "black cow", "t"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    result = _interactive_generation_wizard(app, False, {}, "PL")

    assert result is generated
    assert app.run_calls[0][0:2] == ("black cow", False)
    assert app.processing_calls == []
    assert "0x" in capsys.readouterr().out


def test_interactive_generation_positive_scale_uses_generated_output_without_source_prompt(
    monkeypatch, capsys
):
    from pathlib import Path

    from image_agent.cli import _interactive_generation_wizard
    from image_agent.models import ModelInfo
    upscaled = ImageTaskResult(
        operation="postprocess", status="completed", adapter_id="local.postprocess",
        model_id="RealESRGAN-x4plus", output_path="/tmp/generated-upscaled.png",
    )

    class GenerationApplication:
        def __init__(self):
            self.run_calls = []
            self.validation_calls = []
            self.processing_calls = []

        def generation_models(self):
            return [ModelInfo(
                id="SD-Turbo", labels=("image",), downloaded=True,
                recipe_options={"width": 512, "height": 512, "steps": 4, "cfg_scale": 1.0},
            )]

        def run(self, request, dry_run=False, *, overrides=None, copy_explicit_output=True):
            self.run_calls.append((request, dry_run, overrides, copy_explicit_output))
            generated_path = Path(overrides["output_path"])
            generated_path.write_bytes(b"generated intermediate")
            return ImageTaskResult(
                operation="generate", status="completed", adapter_id="lemonade.generate",
                model_id="SD-Turbo", output_path=str(generated_path),
            )

        def validate_processing(self, **kwargs):
            self.validation_calls.append(kwargs)
            return {"upscale_model_id": "realesr-general-x4v3", "upscale_plan": {"outscale": 2}}

        def process_file(self, input_path, **kwargs):
            self.processing_calls.append((input_path, kwargs))
            return upscaled

    app = GenerationApplication()
    answers = iter(["", "", "", "", "1", "black cow", "t"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)
    result = _interactive_generation_wizard(app, False, {}, "PL")

    assert result is upscaled
    assert app.validation_calls == [{
        "resize_preset": "2x", "output_format": None, "denoise_strength": 0.5,
    }]
    generation_call = app.run_calls[0]
    scratch_path = Path(generation_call[2]["output_path"])
    assert generation_call[0:2] == ("black cow", False)
    assert generation_call[3] is False
    assert scratch_path.parent.name.startswith("image-agent-workflow-")
    assert app.processing_calls == [(
        str(scratch_path),
        {
            "resize_preset": "2x", "resize_dimensions": None,
            "output_format": None, "output_path": None, "denoise_strength": 0.5,
        },
    )]
    assert not scratch_path.parent.exists()
    assert not any("Plik źródłowy" in prompt or "Format" in prompt for prompt in prompts)
    assert prompts[-3:] == ["Skalowanie [0]: ", "Prompt: ", "Czy rozpocząć generowanie? [t/N]: "]
    assert "Skalowanie: 2x" in capsys.readouterr().out


def test_interactive_wizard_defaults_to_auto_and_cancel_prevents_execution(
    monkeypatch, capsys
):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="OnlyModel",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 640, "height": 384},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate",
                status="completed",
                adapter_id="lemonade.generate",
                model_id="OnlyModel",
                output_path="/tmp/out.png",
            )

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "", "test prompt", "n"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))

    code = main([])

    assert code == 1
    assert app.calls == []
    assert "OnlyModel" in capsys.readouterr().out


def test_json_without_request_on_tty_fails_without_waiting_for_stdin(monkeypatch):
    import io

    class TTY(io.StringIO):
        def isatty(self):
            return True

        def read(self, *args, **kwargs):
            pytest.fail("JSON mode must not block waiting for interactive stdin")

    monkeypatch.setattr("sys.stdin", TTY(""))
    with pytest.raises(SystemExit) as caught:
        main(["--json"])
    assert caught.value.code == 2


def test_cli_supports_short_aliases_for_generation_options(
    monkeypatch, capsys, tmp_path
):
    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SDXL-Turbo",
        output_path=str(tmp_path / "out.png"),
        details={},
    )

    class OptionsApplication(FakeApplication):
        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return self.result

    app = OptionsApplication(result=result)
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(
        [
            "Create a space ship",
            "-m",
            "SDXL-Turbo",
            "-w",
            "768",
            "-H",
            "512",
            "-n",
            "4",
            "-c",
            "1.5",
            "-s",
            "123",
            "-o",
            str(tmp_path / "out.png"),
            "-d",
        ]
    )

    assert code == 0
    assert app.calls == [
        (
            "Create a space ship",
            True,
            {
                "model_id": "SDXL-Turbo",
                "width": 768,
                "height": 512,
                "steps": 4,
                "cfg_scale": 1.5,
                "seed": 123,
                "output_path": str(tmp_path / "out.png"),
            },
        )
    ]


def test_list_llm_prints_only_downloaded_chat_models(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    class ModelListApplication:
        def interpreter_models(self):
            return (
                ModelInfo(id="Bonsai-4B-gguf", labels=("chat",), downloaded=True),
                ModelInfo(id="Qwen3-0.6B-GGUF", labels=("chat",), downloaded=True),
            )

    monkeypatch.setattr("image_agent.cli.ImageApplication", ModelListApplication)

    code = main(["--list-llm"])

    assert code == 0
    assert capsys.readouterr().out.splitlines() == ["Bonsai-4B-gguf", "Qwen3-0.6B-GGUF"]


def test_help_documents_interpreter_llm_option(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    output = capsys.readouterr().out
    assert "--llm" in output
    assert "interpret" in output.lower()


def test_cli_passes_llm_override_to_app_config(monkeypatch, capsys):
    from image_agent.config import AppConfig

    result = ImageTaskResult(
        operation="inspect", status="completed", adapter_id="local.inspect",
        model_id=None, output_path=None, details={},
    )
    app = FakeApplication(result=result)
    captured = {}

    def make_app(config=None):
        captured["config"] = config
        return app

    monkeypatch.setattr("image_agent.cli.ImageApplication", make_app)

    code = main(["Sprawdź obraz /tmp/a.png", "--llm", "Bonsai"])

    assert code == 0
    assert isinstance(captured["config"], AppConfig)
    assert captured["config"].interpreter_model == "Bonsai"


def test_help_has_short_h_alias(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["-h"])

    assert caught.value.code == 0
    assert "--help" in capsys.readouterr().out


def test_help_default_language_is_polish(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    out = capsys.readouterr().out
    assert "image-agent" in out
    assert "Szerokość generowania" in out
    assert "Generation width" not in out


def test_help_polish_translates_argparse_boilerplate_and_request_id(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "użycie:" in out
    assert "Argumenty pozycyjne:" in out
    assert "Opcje:" in out
    assert "Pokaż tę pomoc i zakończ działanie" in out
    assert "Identyfikator korelacyjny dołączany do odpowiedzi JSON (wymaga --json)" in out
    assert "usage:" not in out
    assert "positional arguments:" not in out
    assert "options:" not in out
    assert "show this help message and exit" not in out
    assert "Correlation ID echoed" not in out


def test_help_english_keeps_argparse_boilerplate_and_request_id_english(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help", "--lang", "EN"])

    assert caught.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "usage:" in out
    assert "positional arguments:" in out
    assert "options:" in out
    assert "show this help message and exit" in out
    assert "Correlation ID echoed in JSON responses (requires --json)" in out


def test_help_english_with_lang_en(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help", "--lang", "EN"])

    assert caught.value.code == 0
    out = capsys.readouterr().out
    assert "Generation width in pixels" in out
    assert "Generation height in pixels" in out
    assert "Name or ID prefix" in out
    assert "--llm" in out
    assert "Interface language: PL or EN" in out
    assert "Szerokosc" not in out


def test_help_short_h_english_with_lang(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["-h", "--lang", "EN"])

    assert caught.value.code == 0
    out = capsys.readouterr().out
    assert "--help" in out
    assert "Generation width in pixels" in out
    assert "Szerokosc" not in out


def test_error_width_height_in_english(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["Wygeneruj obraz", "--width", "512", "--lang", "EN"])

    assert caught.value.code == 2
    err = capsys.readouterr().err
    assert "--width and --height must be provided together" in err
    assert "muszą być podane razem" not in err


def test_error_width_height_in_polish_by_default(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["Wygeneruj obraz", "--width", "512"])

    assert caught.value.code == 2
    err = capsys.readouterr().err
    assert "--width i --height muszą być podane razem" in err


def test_interactive_wizard_english(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate",
                status="dry_run",
                adapter_id="lemonade.generate",
                model_id="SD-Turbo",
                output_path="/tmp/generated.png",
            )

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "A geometric bird", "y"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["--lang", "EN"])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Choose LLM model [1]: ",
        "Width [512]: ",
        "Height [512]: ",
        "Upscaling [0]: ",
        "Prompt: ",
        "Start generation? [y/N]: "
    ]
    assert app.calls == [
        (
            "A geometric bird",
            False,
            {"model_id": "SD-Turbo", "width": 512, "height": 512},
        )
    ]
    assert "2. auto" in captured.out
    assert "Choose image generation model:" in captured.out
    assert "Summary:" in captured.out


def test_invalid_lang_value_fails(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--lang", "FR"])
    assert caught.value.code == 2


def test_wizard_language_english_selection(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate",
                status="dry_run",
                adapter_id="lemonade.generate",
                model_id="SD-Turbo",
                output_path="/tmp/generated.png",
            )

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["2", "", "", "", "", "A geometric bird", "y"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main([])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Język / Language [1]: ",
        "Choose LLM model [1]: ",
        "Width [512]: ",
        "Height [512]: ",
        "Upscaling [0]: ",
        "Prompt: ",
        "Start generation? [y/N]: "
    ]
    assert app.calls == [
        (
            "A geometric bird",
            False,
            {"model_id": "SD-Turbo", "width": 512, "height": 512},
        )
    ]
    assert "Choose image generation model:" in captured.out
    assert "Summary:" in captured.out


def test_wizard_language_menu_skipped_with_explicit_lang(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                )
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate",
                status="dry_run",
                adapter_id="lemonade.generate",
                model_id="SD-Turbo",
                output_path="/tmp/generated.png",
            )

    app = WizardApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "A geometric bird", "y"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["--lang", "EN"])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Choose LLM model [1]: ",
        "Width [512]: ",
        "Height [512]: ",
        "Upscaling [0]: ",
        "Prompt: ",
        "Start generation? [y/N]: "
    ]
    assert "Język / Language" not in captured.out
    assert "Choose language" not in captured.out


def test_interactive_generation_lists_chat_models_and_uses_selected_llm(
    monkeypatch, capsys
):
    from image_agent.models import ModelInfo

    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path="/tmp/generated.png",
    )

    class WizardApplication:
        def __init__(self):
            self.calls = []

        def interpreter_models(self):
            return [
                ModelInfo(
                    id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
                    labels=("chat",),
                    downloaded=True,
                ),
                ModelInfo(
                    id="Bonsai-4B-gguf",
                    labels=("chat",),
                    downloaded=True,
                ),
            ]

        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return result

    app = WizardApplication()
    configs = []

    def make_app(config=None):
        configs.append(config)
        return app

    monkeypatch.setattr("image_agent.cli.ImageApplication", make_app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "2", "", "", "", "A blue geometric bird", "t"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main([])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Język / Language [1]: ",
        "Wybierz model LLM [1]: ",
        "Szerokość [512]: ",
        "Wysokość [512]: ",
        "Skalowanie [0]: ",
        "Prompt: ",
        "Czy rozpocząć generowanie? [t/N]: "
    ]
    assert len(configs) == 2
    assert configs[1].interpreter_model == "Bonsai-4B-gguf"
    assert "Qwen2.5-1.5B-Instruct-GGUF-Q6_K" in captured.out
    assert "Bonsai-4B-gguf" in captured.out
    assert "nie gwarantuje jakości interpretacji" in captured.out
    assert app.calls == [
        (
            "A blue geometric bird",
            False,
            {"model_id": "SD-Turbo", "width": 512, "height": 512},
        )
    ]


def test_interactive_generation_stops_when_no_chat_capable_llm_is_available(
    monkeypatch, capsys
):
    class NoInterpreterApplication:
        def interpreter_models(self):
            return ()

        def generation_models(self):
            pytest.fail("generation wizard must not start without an interpreter")

    monkeypatch.setattr(
        "image_agent.cli.ImageApplication", lambda: NoInterpreterApplication()
    )
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    monkeypatch.setattr("builtins.input", lambda _prompt: "")

    code = main([])

    captured = capsys.readouterr()
    assert code == 2
    assert "Brak pobranych modeli LLM z obsługą chat" in captured.err


def test_explicit_llm_option_skips_interactive_llm_selection(monkeypatch, capsys):
    from image_agent.models import ModelInfo

    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path="/tmp/generated.png",
    )

    class WizardApplication:
        def generation_models(self):
            return [
                ModelInfo(
                    id="SD-Turbo",
                    labels=("image",),
                    downloaded=True,
                    recipe_options={"width": 512, "height": 512},
                )
            ]

        def interpreter_models(self):
            pytest.fail("--llm must bypass interactive model discovery")

        def run(self, request, dry_run=False, *, overrides=None):
            return result

    app = WizardApplication()
    configs = []

    def make_app(config=None):
        configs.append(config)
        return app

    monkeypatch.setattr("image_agent.cli.ImageApplication", make_app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["", "", "", "", "A blue geometric bird", "t"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["--llm", "Bonsai-4B-gguf"])

    assert code == 0
    assert configs[0].interpreter_model == "Bonsai-4B-gguf"
    assert "Wybierz model LLM" not in " ".join(prompts)
    assert prompts == [
        "Język / Language [1]: ",
        "Szerokość [512]: ",
        "Wysokość [512]: ",
        "Skalowanie [0]: ",
        "Prompt: ",
        "Czy rozpocząć generowanie? [t/N]: "
    ]


def test_interpreter_selection_defaults_to_first_available_when_configured_model_missing(
    monkeypatch, capsys
):
    from image_agent.cli import _prompt_interpreter_model
    from image_agent.models import ModelInfo

    models = [
        ModelInfo(id="Bonsai-4B-gguf", labels=("chat",), downloaded=True),
        ModelInfo(id="Qwen3VL-4B-Instruct-Q4_K_M", labels=("chat",), downloaded=True),
    ]
    prompts = []
    monkeypatch.setattr(
        "builtins.input", lambda prompt: prompts.append(prompt) or ""
    )

    selected = _prompt_interpreter_model(models, "Qwen2.5-1.5B-Instruct-GGUF-Q6_K")

    assert selected == "Bonsai-4B-gguf"
    assert prompts == ["Wybierz model LLM [1]: "]
    captured = capsys.readouterr().out
    assert "Bonsai-4B-gguf" in captured
    assert "Bonsai-4B-gguf (domyślny)" in captured


def test_interpreter_selection_accepts_exact_model_id(monkeypatch):
    from image_agent.cli import _prompt_interpreter_model
    from image_agent.models import ModelInfo

    models = [
        ModelInfo(id="Bonsai-4B-gguf", labels=("chat",), downloaded=True),
        ModelInfo(id="Qwen3VL-4B-Instruct-Q4_K_M", labels=("chat",), downloaded=True),
    ]
    monkeypatch.setattr(
        "builtins.input", lambda _prompt: "Qwen3VL-4B-Instruct-Q4_K_M"
    )

    selected = _prompt_interpreter_model(models, "Bonsai-4B-gguf")

    assert selected == "Qwen3VL-4B-Instruct-Q4_K_M"


def test_interpreter_selection_resolves_configured_model_prefix(monkeypatch):
    from image_agent.cli import _prompt_interpreter_model
    from image_agent.models import ModelInfo

    models = [
        ModelInfo(
            id="Qwen2.5-1.5B-Instruct-GGUF-Q6_K",
            labels=("chat",),
            downloaded=True,
        ),
        ModelInfo(id="Qwen3-0.6B-GGUF", labels=("chat",), downloaded=True),
    ]
    monkeypatch.setattr("builtins.input", lambda _prompt: "")

    selected = _prompt_interpreter_model(models, "Qwen2.5")

    assert selected == "Qwen2.5-1.5B-Instruct-GGUF-Q6_K"


def test_help_polish_uses_polish_prose_for_model_and_upscaling(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    output = capsys.readouterr().out
    assert "niezależny od używanego modelu" in output
    assert "skalowanie AI" in output
    assert "model-agnostic" not in output
    assert "AI upscale" not in output

def test_format_flag_does_not_consume_positional_prompt_when_flag_comes_first():
    from image_agent.cli import _prepare_format_flag_args

    args = _prepare_format_flag_args(["-f", "Wygeneruj kota", "--dry-run"])
    parsed = __import__("image_agent.cli", fromlist=["build_parser"]).build_parser().parse_args(args)

    assert parsed.text == "Wygeneruj kota"
    assert parsed.output_format == "__interactive__"


def test_format_flag_accepts_explicit_graphic_format_before_prompt():
    from image_agent.cli import _prepare_format_flag_args

    args = _prepare_format_flag_args(["-f", "AVIF", "Wygeneruj kota"])
    parsed = __import__("image_agent.cli", fromlist=["build_parser"]).build_parser().parse_args(args)

    assert parsed.text == "Wygeneruj kota"
    assert parsed.output_format == "AVIF"


def test_format_flag_accepts_prompt_before_flag():
    from image_agent.cli import _prepare_format_flag_args

    args = _prepare_format_flag_args(["Wygeneruj kota", "--format", "PNG"])
    parsed = __import__("image_agent.cli", fromlist=["build_parser"]).build_parser().parse_args(args)

    assert parsed.text == "Wygeneruj kota"
    assert parsed.output_format == "PNG"


def test_format_flag_without_value_starts_interactive_format_selection():
    from image_agent.cli import _prepare_format_flag_args

    args = _prepare_format_flag_args(["-f"])
    parsed = __import__("image_agent.cli", fromlist=["build_parser"]).build_parser().parse_args(args)

    assert parsed.text is None
    assert parsed.output_format == "__interactive__"


def test_cli_output_format_choices_include_graphic_formats_but_exclude_documents():
    from image_agent.image_ops import available_image_output_formats

    formats = available_image_output_formats()

    assert {"AVIF", "BMP", "GIF", "ICO", "JPEG", "JPEG2000", "PNG", "TIFF", "WEBP"} <= set(formats)
    assert not {"PDF", "EPS", "PS", "IM"} & set(formats)

def test_cli_accepts_format_flag_before_generation_prompt(monkeypatch, capsys):
    result = ImageTaskResult(
        operation="generate",
        status="dry_run",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path="/tmp/generated.png",
        details={},
    )

    class ProcessingApplication:
        def __init__(self):
            self.calls = []

        def validate_processing(self, **kwargs):
            self.calls.append(("validate", kwargs))
            return {"upscale_plan": None, "upscale_model_id": None}

        def run(self, request, dry_run=False):
            self.calls.append(("run", request, dry_run))
            return result

    app = ProcessingApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["-f", "AVIF", "Wygeneruj statek kosmiczny", "--dry-run"])

    assert code == 0
    assert ("run", "Wygeneruj statek kosmiczny", True) in app.calls
    assert ("validate", {
        "resize_preset": None,
        "output_format": "AVIF",
        "denoise_strength": 0.5,
    }) in app.calls
    assert "AVIF" in capsys.readouterr().out


def test_cli_temporary_output_disables_copy_to_configured_output(monkeypatch, capsys, tmp_path):
    result = ImageTaskResult(
        operation="generate",
        status="completed",
        adapter_id="lemonade.generate",
        model_id="SD-Turbo",
        output_path=str(tmp_path / "intermediate.png"),
        details={},
    )

    class TemporaryOutputApplication:
        def __init__(self):
            self.calls = []

        def run(self, request, dry_run=False, *, overrides=None, copy_explicit_output=True):
            self.calls.append((request, dry_run, overrides, copy_explicit_output))
            return result

    app = TemporaryOutputApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main([
        "Wygeneruj obraz",
        "--output", str(tmp_path / "intermediate.png"),
        "--temporary-output",
    ])

    assert code == 0
    assert app.calls == [(
        "Wygeneruj obraz",
        False,
        {"output_path": str(tmp_path / "intermediate.png")},
        False,
    )]


def test_cli_temporary_output_requires_explicit_path(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["Wygeneruj obraz", "--temporary-output"])
    assert caught.value.code == 2


def test_cli_temporary_output_rejects_paths_outside_system_temp(monkeypatch):
    with pytest.raises(SystemExit) as caught:
        main([
            "Wygeneruj obraz",
            "--output", "/home/frs/Obrazy/lemonade/intermediate.png",
            "--temporary-output",
        ])
    assert caught.value.code == 2


def test_cli_temporary_output_rejects_combined_postprocessing(monkeypatch):
    with pytest.raises(SystemExit) as caught:
        main([
            "Wygeneruj obraz",
            "--output", "/tmp/image-agent-task/generated.png",
            "--temporary-output",
            "-r", "2x",
        ])
    assert caught.value.code == 2
