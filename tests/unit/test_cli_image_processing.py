import pytest

from image_agent.cli import build_parser, main, upscale_preset_plan
from image_agent.image_ops import available_output_formats


@pytest.mark.parametrize(
    "preset,outscale",
    [
        ("2x", 2),
        ("3x", 3),
        ("4x", 4),
        ("8x", 8),
        ("16x", 16),
    ],
)
def test_upscale_preset_plan_uses_one_requested_output_scale(preset, outscale):
    assert upscale_preset_plan(preset) == {
        "preset": preset,
        "outscale": outscale,
    }


def test_cli_accepts_combined_generation_processing_flags():
    args = build_parser().parse_args([
        "Różowy pies", "-m", "MODEL", "-n", "30", "-s", "123",
        "-W", "1024", "-H", "1024", "-c", "7.5", "-f", "webp", "-r", "4x",
    ])

    assert args.text == "Różowy pies"
    assert args.width == 1024
    assert args.height == 1024
    assert args.output_format == "webp"
    assert args.resize_preset == "4x"
    assert args.denoise_strength is None


def test_cli_accepts_realesrgan_denoise_strength():
    args = build_parser().parse_args(["Różowy pies", "-r", "3x", "-dn", "0.8"])

    assert args.resize_preset == "3x"
    assert args.denoise_strength == 0.8


def test_cli_rejects_denoise_strength_without_resize(monkeypatch):
    with pytest.raises(SystemExit):
        main(["Różowy pies", "-dn", "0.8"])


def test_cli_bare_resize_and_format_flags_are_interactive_modes():
    args = build_parser().parse_args(["-r", "-f"])

    assert args.resize_preset == "__interactive__"
    assert args.output_format == "__interactive__"


def test_available_output_formats_are_actual_pillow_encoders():
    formats = available_output_formats()

    assert "PNG" in formats
    assert "JPEG" in formats
    assert "WEBP" in formats
    assert formats == tuple(sorted(set(formats)))


def test_cli_generation_flags_preview_confirm_then_postprocess(monkeypatch, capsys, tmp_path):
    from pathlib import Path

    from image_agent.application import ImageTaskResult

    class ProcessingApplication:
        def __init__(self):
            self.run_calls = []
            self.processing_calls = []
            self.validation_calls = []

        def validate_processing(self, **kwargs):
            self.validation_calls.append(kwargs)
            return {"upscale_model_id": "realesr-general-x4v3", "upscale_plan": None}

        def run(self, request, dry_run=False, *, overrides=None, copy_explicit_output=True):
            self.run_calls.append((request, dry_run, overrides, copy_explicit_output))
            if dry_run:
                output_path = tmp_path / "preview.png"
            else:
                output_path = Path(overrides["output_path"])
                output_path.write_bytes(b"generated intermediate")
            return ImageTaskResult(
                operation="generate", status="dry_run" if dry_run else "completed",
                adapter_id="lemonade.generate", model_id="SDXL-Turbo",
                output_path=str(output_path),
            )

        def process_file(self, input_path, **kwargs):
            self.processing_calls.append((input_path, kwargs))
            return ImageTaskResult(
                operation="postprocess", status="completed",
                adapter_id="local.postprocess", model_id="RealESRGAN-x4plus",
                output_path=str(tmp_path / "final.webp"),
            )

    app = ProcessingApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    monkeypatch.setattr("builtins.input", lambda _prompt: "t")

    code = main(["Różowy pies", "-m", "SDXL-Turbo", "-n", "30", "-s", "123",
                 "-W", "1024", "-H", "1024", "-c", "7.5", "-f", "webp", "-r", "4x",
                 "-dn", "0.7", "--lang", "PL"])

    assert code == 0
    assert app.run_calls[0] == ("Różowy pies", True, {
        "model_id": "SDXL-Turbo", "width": 1024, "height": 1024,
        "steps": 30, "cfg_scale": 7.5, "seed": 123,
    }, True)
    generation_call = app.run_calls[1]
    assert generation_call[0:2] == ("Różowy pies", False)
    assert generation_call[2]["model_id"] == "SDXL-Turbo"
    assert generation_call[2]["output_path"].endswith("/generated.png")
    assert generation_call[3] is False
    scratch_path = Path(generation_call[2]["output_path"])
    assert scratch_path.parent.name.startswith("image-agent-workflow-")
    assert app.validation_calls == [{
        "resize_preset": "4x", "output_format": "WEBP", "denoise_strength": 0.7,
    }]
    assert app.processing_calls == [(
        str(scratch_path),
        {
            "resize_preset": "4x", "resize_dimensions": None, "output_format": "WEBP",
            "output_path": None, "denoise_strength": 0.7,
        },
    )]
    assert not scratch_path.parent.exists()
    assert "Podgląd generowania i przetwarzania" in capsys.readouterr().out


def test_cli_generation_processing_dry_run_does_not_execute_generation_or_processing(
    monkeypatch, capsys, tmp_path
):
    from image_agent.application import ImageTaskResult

    class DryRunApplication:
        def __init__(self):
            self.calls = []

        def validate_processing(self, **kwargs):
            return {"upscale_model_id": "realesr-general-x4v3", "upscale_plan": None}

        def run(self, request, dry_run=False, *, overrides=None):
            self.calls.append((request, dry_run, overrides))
            return ImageTaskResult(
                operation="generate", status="dry_run", adapter_id="lemonade.generate",
                model_id="SDXL-Turbo", output_path=str(tmp_path / "generated.png"),
            )

        def process_file(self, *args, **kwargs):
            pytest.fail("dry-run must not execute post-processing")

    app = DryRunApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)

    code = main(["Różowy pies", "-r", "8x", "-f", "png", "--dry-run"])

    assert code == 0
    assert app.calls == [("Różowy pies", True, None)]
    assert "'outscale': 8.0" in capsys.readouterr().out



def test_standalone_resize_and_format_wizard_asks_source_only_once(monkeypatch, capsys):
    from image_agent.application import ImageTaskResult

    class FileApplication:
        def __init__(self):
            self.calls = []

        def process_file(self, input_path, **kwargs):
            self.calls.append((input_path, kwargs))
            return ImageTaskResult(
                operation="postprocess",
                status="dry_run" if kwargs.get("dry_run") else "completed",
                adapter_id="local.postprocess", model_id="RealESRGAN-x4plus",
                output_path="/tmp/source-2x.webp",
            )

    app = FileApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("image_agent.cli.available_image_output_formats", lambda: ("PNG", "JPEG", "WEBP"))
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    answers = iter(["2", "3", "/tmp/source.png", "t"])
    prompts = []

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    code = main(["-r", "-f", "--lang", "PL"])

    assert code == 0
    assert sum("Plik źródłowy" in prompt for prompt in prompts) == 1
    assert prompts.index("Wybór [0]: ") < prompts.index("Format [numer]: ") < prompts.index("Plik źródłowy: ")
    assert app.calls == [
        ("/tmp/source.png", {
            "resize_preset": "2x", "resize_dimensions": None,
            "output_format": "WEBP", "denoise_strength": 0.5, "dry_run": True,
        }),
        ("/tmp/source.png", {
            "resize_preset": "2x", "resize_dimensions": None,
            "output_format": "WEBP", "denoise_strength": 0.5,
        }),
    ]
    assert "Podgląd operacji" in capsys.readouterr().out



def test_standalone_file_wizard_skips_format_and_source_prompts_for_zero_x(monkeypatch, capsys):
    from image_agent.cli import _interactive_file_wizard

    prompts = []

    answers = iter(["0", "t"])

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    class UnusedApplication:
        def process_file(self, *args, **kwargs):
            pytest.fail("0x must not start file processing")

    result = _interactive_file_wizard(
        UnusedApplication(), "__interactive__", "__interactive__", False, "PL"
    )

    assert result is False
    assert len(prompts) == 2
    assert "Wybór" in prompts[0]
    assert "Czy potwierdzasz" in prompts[1]
    assert not any("Plik źródłowy" in prompt or "Format" in prompt for prompt in prompts)
    output = capsys.readouterr().out
    assert "0x" in output
    assert "Podsumowanie" in output


def test_main_zero_x_skips_format_and_source_prompts(monkeypatch, capsys):
    class UnusedApplication:
        def process_file(self, *args, **kwargs):
            pytest.fail("0x must not start file processing")

    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: UnusedApplication())
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    prompts = []

    answers = iter(["0", "t"])

    def fake_input(prompt):
        prompts.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    assert main(["-r", "-f", "--lang", "PL"]) == 0
    assert len(prompts) == 2
    assert "Wybór" in prompts[0]
    assert "Czy potwierdzasz" in prompts[1]
    output = capsys.readouterr().out
    assert "format wyjściowy i plik źródłowy" in output
    assert "Podsumowanie" in output


def test_upscale_preset_plan_supports_custom_integer_and_fractional_factors():
    assert upscale_preset_plan("5x") == {"preset": "5x", "outscale": 5}
    assert upscale_preset_plan("6x") == {"preset": "6x", "outscale": 6}
    assert upscale_preset_plan("2.5x") == {"preset": "2.5x", "outscale": 2.5}
    assert upscale_preset_plan("5,5x") == {"preset": "5.5x", "outscale": 5.5}


def test_upscale_preset_plan_rejects_non_upscale_and_invalid_custom_factors():
    for value in ("0.5x", "1x", "abcx", "infx", "-2x"):
        with pytest.raises(ValueError):
            upscale_preset_plan(value)


def test_interactive_upscale_defaults_to_no_upscaling(monkeypatch, capsys):
    from image_agent.cli import _choose_resize_preset

    monkeypatch.setattr("builtins.input", lambda _prompt: "")
    assert _choose_resize_preset("__interactive__", "PL") == (None, None)
    output = capsys.readouterr().out
    assert "0x" in output
    assert "4x" in output
    assert "8x" in output
    assert "16x" in output
    assert "włas" in output.casefold()


def test_interactive_upscale_accepts_custom_factor(monkeypatch):
    from image_agent.cli import _choose_resize_preset

    answers = iter(["7", "5.5x"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    assert _choose_resize_preset("__interactive__", "PL") == ("5.5x", None)


def test_explicit_zero_x_means_no_upscaling():
    from image_agent.cli import _choose_resize_preset

    assert _choose_resize_preset("0x", "PL") == (None, None)


def test_combined_generation_processing_uses_temporary_generation_artifact(
    monkeypatch, capsys, tmp_path
):
    from pathlib import Path

    from image_agent.application import ImageTaskResult

    class ProcessingApplication:
        def __init__(self):
            self.run_calls = []
            self.processing_calls = []

        def validate_processing(self, **kwargs):
            return {"upscale_model_id": "realesr-general-x4v3", "upscale_plan": None}

        def run(self, request, dry_run=False, *, overrides=None, copy_explicit_output=True):
            self.run_calls.append((request, dry_run, overrides, copy_explicit_output))
            if dry_run:
                return ImageTaskResult(
                    operation="generate", status="dry_run", adapter_id="lemonade.generate",
                    model_id="SD-Turbo", output_path=str(tmp_path / "preview.png"),
                )
            generated_path = Path(overrides["output_path"])
            generated_path.write_bytes(b"intermediate")
            return ImageTaskResult(
                operation="generate", status="completed", adapter_id="lemonade.generate",
                model_id="SD-Turbo", output_path=str(generated_path),
            )

        def process_file(self, input_path, **kwargs):
            self.processing_calls.append((input_path, kwargs))
            assert Path(input_path).is_file()
            return ImageTaskResult(
                operation="postprocess", status="completed", adapter_id="local.postprocess",
                model_id="RealESRGAN-x4plus", output_path=str(tmp_path / "final.webp"),
            )

    app = ProcessingApplication()
    monkeypatch.setattr("image_agent.cli.ImageApplication", lambda: app)
    monkeypatch.setattr("sys.stdin", type("TTY", (), {"isatty": lambda self: True})())
    monkeypatch.setattr("builtins.input", lambda _prompt: "t")

    code = main([
        "Różowy pies", "-r", "2x", "-f", "webp", "--lang", "PL",
        "--output", str(tmp_path / "final-deliverable.webp"),
    ])

    assert code == 0
    assert len(app.run_calls) == 2
    execution_call = app.run_calls[1]
    scratch_path = Path(execution_call[2]["output_path"])
    assert scratch_path.parent != tmp_path
    assert scratch_path.parent.name.startswith("image-agent-workflow-")
    assert execution_call[3] is False
    assert app.processing_calls[0][0] == str(scratch_path)
    assert not scratch_path.parent.exists()
    assert app.processing_calls[0][1]["output_path"] == str(tmp_path / "final-deliverable.webp")
