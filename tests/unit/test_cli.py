import json

import pytest

from image_agent.cli import main
from image_agent.application import ImageTaskResult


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

    captured = capsys.readouterr()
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
    answers = iter(["", "", "", "Wygeneruj ptaka", "t"])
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
    import sys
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
    answers = iter(["", "", "", "", "", "", "A geometryczny ptak", "t"])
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
        "Model [3]: ",
        "Szerokość [512]: ",
        "Wysokość [512]: ",
        "Liczba kroków [4]: ",
        "CFG Scale [1.0]: ",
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


def test_interactive_wizard_defaults_to_auto_and_cancel_prevents_execution(
    monkeypatch, capsys
):
    from image_agent.models import ModelInfo

    class WizardApplication:
        def __init__(self):
            self.calls = []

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
    answers = iter(["", "", "", "test prompt", "n"])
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
    answers = iter(["", "", "A geometric bird", "y"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["--lang", "EN"])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Width [512]: ",
        "Height [512]: ",
        "Prompt: ",
        "Start generation? [y/N]: ",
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
    answers = iter(["2", "", "", "A geometric bird", "y"])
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
        "Width [512]: ",
        "Height [512]: ",
        "Prompt: ",
        "Start generation? [y/N]: ",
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
    answers = iter(["", "", "A geometric bird", "y"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["--lang", "EN"])

    captured = capsys.readouterr()
    assert code == 0
    assert prompts == [
        "Width [512]: ",
        "Height [512]: ",
        "Prompt: ",
        "Start generation? [y/N]: ",
    ]
    assert "Język / Language" not in captured.out
    assert "Choose language" not in captured.out
