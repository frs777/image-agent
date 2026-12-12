from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .application import ImageApplication
from .catalog import ModelCatalog, resolve_chat_model
from .config import AppConfig
from .delegation import build_error_payload, build_success_payload, validate_request_id
from .image_ops import available_image_output_formats, upscale_preset_plan
from .locales import DEFAULT_LANG, t
from .models import ModelInfo


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return parsed


def _request_id(value: str) -> str:
    try:
        validated = validate_request_id(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if validated is None:
        raise argparse.ArgumentTypeError("request ID is required")
    return validated


class _LocalizedArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, lang: str = DEFAULT_LANG, **kwargs):
        self._lang = lang
        super().__init__(*args, **kwargs)

    def format_help(self) -> str:
        help_text = super().format_help()
        return help_text.replace("usage:", t("cli.help.usage", self._lang), 1)


def _prepare_format_flag_args(argv: Sequence[str]) -> list[str]:
    """Keep a prompt after bare -f/--format from being consumed as its value."""
    formats = set(available_image_output_formats()) | {"JPG", "JPE"}
    prepared: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token in {"-f", "--format"}:
            next_value = argv[index + 1] if index + 1 < len(argv) else None
            if next_value is not None and not next_value.startswith("-"):
                normalized = next_value.strip().upper()
                if normalized in formats:
                    prepared.extend((token, next_value))
                    index += 2
                    continue
            prepared.append(f"{token}=__interactive__")
            index += 1
            continue
        prepared.append(token)
        index += 1
    return prepared


def build_parser(lang: str = DEFAULT_LANG) -> argparse.ArgumentParser:
    parser = _LocalizedArgumentParser(
        prog="image-agent",
        description=t("cli.description", lang),
        epilog=t("cli.epilog", lang),
        add_help=False,
        lang=lang,
    )
    parser._positionals.title = t("cli.help.positional_arguments", lang)
    parser._optionals.title = t("cli.help.options", lang)
    parser.add_argument("-h", "--help", action="help", help=t("cli.help.help", lang))
    parser.add_argument("text", nargs="?", help=t("cli.help.text", lang))
    parser.add_argument("--request", dest="request_option", help=argparse.SUPPRESS)
    parser.add_argument("-m", "--model", help=t("cli.help.model", lang))
    parser.add_argument("--llm", help=t("cli.help.llm", lang))
    parser.add_argument(
        "--list-llm", action="store_true", help=t("cli.help.list_llm", lang)
    )
    parser.add_argument(
        "-w", "-W", "--width", type=_positive_int, help=t("cli.help.width", lang)
    )
    parser.add_argument(
        "-H", "--height", type=_positive_int, help=t("cli.help.height", lang)
    )
    parser.add_argument(
        "-n", "--steps", type=_positive_int, help=t("cli.help.steps", lang)
    )
    parser.add_argument(
        "-f", "--format", dest="output_format", nargs="?", const="__interactive__",
        help=t("cli.help.format", lang),
    )
    parser.add_argument(
        "-r", "--resize", dest="resize_preset", nargs="?", const="__interactive__",
        help=t("cli.help.resize", lang),
    )
    parser.add_argument(
        "-dn", "--denoise-strength", type=float, dest="denoise_strength",
        help=t("cli.help.denoise_strength", lang),
    )
    parser.add_argument(
        "-c", "--cfg-scale", type=float, help=t("cli.help.cfg_scale", lang)
    )
    parser.add_argument(
        "-s", "--seed", type=_non_negative_int, help=t("cli.help.seed", lang)
    )
    parser.add_argument("-o", "--output", help=t("cli.help.output", lang))
    parser.add_argument(
        "--temporary-output", action="store_true",
        help="Keep an explicit output in the system temporary directory; do not copy it to the output directory.",
    )
    parser.add_argument(
        "-j",
        "--json",
        action="store_true",
        dest="json_output",
        help=t("cli.help.json", lang),
    )
    parser.add_argument(
        "--request-id",
        type=_request_id,
        help=t("cli.help.request_id", lang),
    )
    parser.add_argument(
        "-d", "--dry-run", action="store_true", help=t("cli.help.dry_run", lang)
    )
    parser.add_argument(
        "-l",
        "--lang",
        choices=["PL", "EN"],
        default=DEFAULT_LANG,
        help=t("cli.help.lang", lang),
    )
    return parser


def _choose_output_format(value: str | None, lang: str) -> str | None:
    if value is None:
        return None
    if value == "__interactive__":
        formats = available_image_output_formats()
        print("Dostępne formaty wyjściowe:" if lang == "PL" else "Available output formats:")
        for index, name in enumerate(formats, start=1):
            print(f"  {index}. {name}")
        answer = input("Format [numer]: ").strip()
        try:
            value = formats[int(answer) - 1]
        except (ValueError, IndexError) as exc:
            raise ValueError("Nieprawidłowy wybór formatu" if lang == "PL" else "Invalid format choice") from exc
    normalized = value.strip().upper()
    if normalized in {"JPG", "JPE"}:
        normalized = "JPEG"
    if normalized not in available_image_output_formats():
        raise ValueError(f"Unsupported output format: {value!r}")
    return normalized


def _choose_resize_preset(value: str | None, lang: str) -> tuple[str | None, tuple[int, int] | None]:
    if value is None:
        return None, None
    if value != "__interactive__":
        normalized = value.strip().casefold()
        if normalized in {"0", "0x"}:
            return None, None
        plan = upscale_preset_plan(normalized)
        return str(plan["preset"]), None

    if lang == "EN":
        print("Image scaling:")
        print("  0. No AI upscaling (0x) — default")
        print("  1. Exact dimensions")
        print("  2. AI upscale 2x")
        print("  3. AI upscale 3x")
        print("  4. AI upscale 4x")
        print("  5. AI upscale 8x")
        print("  6. AI upscale 16x")
        print("  7. Custom factor")
        answer = input("Choice [0]: ").strip() or "0"
    else:
        print("Skalowanie:")
        print("  0. Bez powiększania (0x) — domyślnie")
        print("  1. Dokładne wymiary (domyślnie 512x512)")
        print("  2. AI upscale 2x")
        print("  3. AI upscale 3x")
        print("  4. AI upscale 4x")
        print("  5. AI upscale 8x")
        print("  6. AI upscale 16x")
        print("  7. Własny mnożnik (np. 5x, 5.5x, 12x)")
        answer = input("Wybór [0]: ").strip() or "0"

    if answer == "0":
        return None, None
    if answer == "1":
        width_prompt = "Width [512]: " if lang == "EN" else "Szerokość [512]: "
        height_prompt = "Height [512]: " if lang == "EN" else "Wysokość [512]: "
        width = _positive_int(input(width_prompt).strip() or "512")
        height = _positive_int(input(height_prompt).strip() or "512")
        return None, (width, height)
    choices = {"2": "2x", "3": "3x", "4": "4x", "5": "8x", "6": "16x"}
    if answer == "7":
        prompt = "Enter custom upscale factor (e.g. 5x or 5.5x): " if lang == "EN" else "Podaj własny mnożnik (np. 5x lub 5.5x): "
        plan = upscale_preset_plan(input(prompt).strip())
        return str(plan["preset"]), None
    if answer not in choices:
        raise ValueError("Invalid scaling choice" if lang == "EN" else "Nieprawidłowy wybór skalowania")
    return choices[answer], None


def _interactive_file_wizard(
    app, resize_value, format_value, dry_run, lang, denoise_strength=0.5
):
    # A format-only request is conversion, not an upscaling wizard.
    # Do not ask for scaling unless the user explicitly supplied -r/--resize.
    if resize_value is None and format_value is not None:
        preset, dimensions = None, None
    else:
        resize_choice = resize_value if resize_value is not None else "__interactive__"
        preset, dimensions = _choose_resize_preset(resize_choice, lang)
    if preset is None and dimensions is None and (
        format_value is None
        or (resize_value == "__interactive__" and format_value == "__interactive__")
    ):
        if lang == "PL":
            print("Skalowanie 0x wybrane — pominięto format wyjściowy i plik źródłowy.")
            print("Podsumowanie:")
            print("  Skalowanie: wyłączone (0x)")
            print("  Format wyjściowy: pominięty")
            print("  Plik źródłowy: pominięty")
            confirmation = input("Czy potwierdzasz wykonanie z powyższymi parametrami? [t/N]: ")
        else:
            print("0x selected — output format and source file prompts skipped.")
            print("Summary:")
            print("  Upscaling: disabled (0x)")
            print("  Output format: skipped")
            print("  Source file: skipped")
            confirmation = input("Confirm execution with these parameters? [y/N]: ")
        accepted = confirmation.strip().casefold() in ({"t", "tak", "y", "yes"} if lang == "PL" else {"y", "yes"})
        if not accepted:
            return None
        print("Potwierdzono brak operacji; nie zmieniono żadnego pliku." if lang == "PL" else "No-op confirmed; no files were changed.")
        return False

    format_choice = format_value if format_value is not None else "__interactive__"
    output_format = _choose_output_format(format_choice, lang)
    source = input("Plik źródłowy: ").strip()
    if not source:
        raise ValueError("Nie podano pliku źródłowego")
    preview = app.process_file(
        source, resize_preset=preset, resize_dimensions=dimensions,
        output_format=output_format, denoise_strength=denoise_strength, dry_run=True,
    )
    print("Podgląd operacji:")
    print(f"  Źródło: {source}")
    print(f"  Skalowanie: {preset or (f'{dimensions[0]}x{dimensions[1]}' if dimensions else 'bez zmian')}")
    if preset:
        print(f"  Siła odszumiania: {denoise_strength}")
    print(f"  Format: {output_format or 'bez zmian'}")
    print(f"  Wyjście: {preview.output_path}")
    if dry_run:
        return preview
    answer = input("Czy potwierdzasz wykonanie z powyższymi parametrami? [t/N]: ").strip().casefold()
    if answer not in {"t", "tak", "y", "yes"}:
        print("Anulowano.")
        return None
    return app.process_file(
        source, resize_preset=preset, resize_dimensions=dimensions,
        output_format=output_format, denoise_strength=denoise_strength,
    )


def _prompt_language() -> str:
    """Pyta użytkownika o język interfejsu w trybie interaktywnym.

    Zwraca "PL" lub "EN". Pusta odpowiedź oznacza Polski (domyślny).
    Pytanie jest dwujęzyczne, aby było zrozumiałe przed wyborem języka.
    """
    print("Wybierz język / Choose language:")
    print("  1. Polski")
    print("  2. English")
    try:
        answer = input("Język / Language [1]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return DEFAULT_LANG
    if not answer or answer == "1":
        return "PL"
    if answer == "2":
        return "EN"
    return DEFAULT_LANG


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        argv = list(sys.argv[1:])
    lang = DEFAULT_LANG
    for index, arg in enumerate(argv):
        if arg in ("-l", "--lang") and index + 1 < len(argv):
            lang = argv[index + 1]
        elif arg.startswith("--lang="):
            lang = arg.split("=", 1)[1]

    explicit_lang = any(a in ("-l", "--lang") for a in argv) or any(
        a.startswith("--lang=") for a in argv
    )

    parser = build_parser(lang)
    args = parser.parse_args(_prepare_format_flag_args(argv))

    if args.text is not None and args.request_option is not None:
        parser.error(t("error.both_request_and_text", lang))
    if args.request_id is not None and not args.json_output:
        parser.error("--request-id requires --json")
    if args.list_llm and args.request_id is not None:
        parser.error("--request-id cannot be used with --list-llm")
    if (args.width is None) != (args.height is None):
        parser.error(t("error.width_height_together", lang))
    if args.cfg_scale is not None and args.cfg_scale < 0:
        parser.error(t("error.cfg_scale_negative", lang))
    if args.denoise_strength is not None and not 0 <= args.denoise_strength <= 1:
        parser.error("Denoise strength must be between 0 and 1")
    if args.denoise_strength is not None and args.resize_preset is None:
        parser.error("--denoise-strength requires -r/--resize")
    temporary_output_dir = None
    if args.temporary_output:
        if args.text is None and args.request_option is None:
            parser.error("--temporary-output requires an explicit image request")
        if args.resize_preset is not None or args.output_format is not None:
            parser.error("--temporary-output cannot be combined with -r/--resize or -f/--format; combined workflows manage their own temporary files")
        temporary_root = Path("/", "tmp").resolve()
        if args.output is None:
            if args.request_id is None:
                parser.error("--temporary-output without --output requires --request-id so dry-run and execution use the same task directory")
            temporary_output_dir = str(temporary_root / f"image-agent-{args.request_id}")
        else:
            temporary_output_path = Path(args.output).expanduser().resolve()
            try:
                temporary_output_path.relative_to(temporary_root)
            except ValueError:
                parser.error("--temporary-output path must be inside /tmp")

    request = args.request_option if args.request_option is not None else args.text
    overrides = {
        key: value
        for key, value in {
            "model_id": args.model,
            "width": args.width,
            "height": args.height,
            "steps": args.steps,
            "cfg_scale": args.cfg_scale,
            "seed": args.seed,
            "output_path": args.output,
        }.items()
        if value is not None
    }

    if args.list_llm:
        if request is not None or args.request_option is not None:
            parser.error("--list-llm cannot be combined with an image request")
        try:
            models = ImageApplication().interpreter_models()
        except Exception as exc:  # noqa: BLE001 - CLI boundary formats all runtime failures.
            print(f"{t('error.prefix', lang)}{exc}", file=sys.stderr)
            return 2
        if not models:
            print("Brak pobranych modeli oznaczonych jako chat." if lang == "PL" else "No downloaded chat-capable models found.")
        else:
            for model in models:
                print(model.id)
        return 0

    app = (
        ImageApplication(config=AppConfig.from_env(interpreter_model=args.llm))
        if args.llm is not None
        else ImageApplication()
    )
    if request is None and sys.stdin.isatty() and not args.json_output:
        if not explicit_lang:
            chosen = _prompt_language()
            lang = chosen or lang
        try:
            if args.resize_preset is not None or args.output_format is not None:
                result = _interactive_file_wizard(
                    app, args.resize_preset, args.output_format, args.dry_run, lang,
                    args.denoise_strength if args.denoise_strength is not None else 0.5,
                )
            else:
                if args.llm is None:
                    configured_llm = AppConfig.from_env().interpreter_model
                    selected_llm = _prompt_interpreter_model(
                        app.interpreter_models(), configured_llm, lang
                    )
                    if selected_llm != configured_llm:
                        app = ImageApplication(
                            config=AppConfig.from_env(interpreter_model=selected_llm)
                        )
                result = _interactive_generation_wizard(app, args.dry_run, overrides, lang)
        except (EOFError, KeyboardInterrupt):
            print(f"\n{t('wizard.cancelled', lang)}")
            return 1
        except Exception as exc:  # noqa: BLE001 - wizard boundary returns concise user-facing errors.
            print(f"{t('error.prefix', lang)}{exc}", file=sys.stderr)
            return 2
        if result is False:
            return 0
        if result is None:
            return 1
        _print_human_result(result, lang)
        return 3 if result.status == "needs_selection" else 0

    if request is None and (args.resize_preset is not None or args.output_format is not None) and not sys.stdin.isatty():
        parser.error("Source-file processing without a prompt requires an interactive terminal")
    if request is None and args.json_output and sys.stdin.isatty():
        parser.error(t("error.json_requires_request", lang))
    if request is None:
        try:
            request = sys.stdin.read().strip()
        except OSError:
            request = ""
    if not request or not request.strip():
        parser.error(t("error.empty_request", lang))

    processing_requested = args.resize_preset is not None or args.output_format is not None
    if processing_requested:
        try:
            resize_preset, resize_dimensions = _choose_resize_preset(args.resize_preset, lang)
            output_format = _choose_output_format(args.output_format, lang)
            denoise_strength = (
                args.denoise_strength if args.denoise_strength is not None else 0.5
            )
            processing_plan = app.validate_processing(
                resize_preset=resize_preset,
                output_format=output_format,
                denoise_strength=denoise_strength,
            )
            if args.json_output and not args.dry_run:
                raise ValueError("--json with -r/-f is supported only together with --dry-run")
            if not args.dry_run and not sys.stdin.isatty():
                raise ValueError("Processing flags require an interactive confirmation; rerun with a terminal or use --dry-run")
            preview = _run_application(app, request, True, overrides)
            if preview.status == "needs_selection":
                if not sys.stdin.isatty():
                    result = preview
                    if args.json_output:
                        print(json.dumps(build_success_payload(result, args.request_id), ensure_ascii=False))
                    else:
                        _print_human_result(result, lang)
                    return 3
                selected = _prompt_model_selection(preview.available_models, lang)
                if selected is None:
                    return 1
                overrides["model_id"] = selected
                preview = _run_application(app, request, True, overrides)
            if args.json_output:
                payload = preview.to_dict()
                payload["postprocess"] = {
                    "resize_preset": resize_preset,
                    "resize_dimensions": resize_dimensions,
                    "output_format": output_format,
                    "upscale_plan": processing_plan["upscale_plan"],
                    "upscale_model_id": processing_plan["upscale_model_id"],
                    "denoise_strength": denoise_strength if resize_preset else None,
                }
                print(json.dumps(build_success_payload(payload, args.request_id), ensure_ascii=False))
            else:
                print("Podgląd generowania i przetwarzania:")
                _print_human_result(preview, lang)
                print(f"  AI upscale: {resize_preset or 'nie'}")
                if resize_preset:
                    print(f"  Plan AI: {upscale_preset_plan(resize_preset)}")
                    print(f"  Model AI: {processing_plan['upscale_model_id']}")
                    print(f"  Siła odszumiania: {denoise_strength}")
                elif resize_dimensions:
                    print(f"  Resize: {resize_dimensions[0]}x{resize_dimensions[1]}")
                print(f"  Format wyjściowy: {output_format or 'format modelu'}")
            if args.dry_run:
                return 3 if preview.status == "needs_selection" else 0
            answer = input("Czy potwierdzasz wykonanie z powyższymi parametrami? [t/N]: ").strip().casefold()
            if answer not in {"t", "tak", "y", "yes"}:
                print("Anulowano.")
                return 1
            result = _execute_generation_and_postprocess(
                app,
                request,
                overrides,
                resize_preset=resize_preset,
                resize_dimensions=resize_dimensions,
                output_format=output_format,
                denoise_strength=denoise_strength,
            )
        except Exception as exc:  # noqa: BLE001 - top-level task boundary serializes every failure.
            if args.json_output:
                print(json.dumps(build_error_payload(exc, args.request_id), ensure_ascii=False), file=sys.stderr)
            else:
                print(f"{t('error.prefix', lang)}{exc}", file=sys.stderr)
            return 2
    else:
        try:
            result = _run_application(
                app, request, args.dry_run, overrides,
                copy_explicit_output=not args.temporary_output,
                temporary_output_dir=temporary_output_dir,
            )
            if (
                result.status == "needs_selection"
                and not args.json_output
                and sys.stdin.isatty()
            ):
                selected = _prompt_model_selection(result.available_models, lang)
                if selected is not None:
                    overrides["model_id"] = selected
                    result = _run_application(
                        app,
                        request,
                        args.dry_run,
                        overrides,
                        copy_explicit_output=not args.temporary_output,
                        temporary_output_dir=temporary_output_dir,
                    )
        except Exception as exc:  # noqa: BLE001 - top-level task boundary serializes every failure.
            if args.json_output:
                print(
                    json.dumps(build_error_payload(exc, args.request_id), ensure_ascii=False),
                    file=sys.stderr,
                )
            else:
                print(f"{t('error.prefix', lang)}{exc}", file=sys.stderr)
            return 2

    if args.json_output:
        print(json.dumps(build_success_payload(result, args.request_id), ensure_ascii=False))
    else:
        _print_human_result(result, lang)
    return 3 if result.status == "needs_selection" else 0


def _run_application(
    app,
    request: str,
    dry_run: bool,
    overrides: dict | None,
    *,
    copy_explicit_output: bool = True,
    temporary_output_dir: str | None = None,
):
    kwargs = {}
    if overrides:
        kwargs["overrides"] = overrides
    if not copy_explicit_output:
        kwargs["copy_explicit_output"] = False
    if temporary_output_dir is not None:
        kwargs["temporary_output_dir"] = temporary_output_dir
    return app.run(request, dry_run=dry_run, **kwargs)


def _execute_generation_and_postprocess(
    app,
    request: str,
    overrides: dict | None,
    *,
    resize_preset: str | None,
    resize_dimensions: tuple[int, int] | None = None,
    output_format: str | None = None,
    denoise_strength: float = 0.5,
):
    """Keep the generated source private until post-processing produces the deliverable."""
    from tempfile import TemporaryDirectory

    generation_overrides = dict(overrides or {})
    final_output_path = generation_overrides.pop("output_path", None)
    with TemporaryDirectory(prefix="image-agent-workflow-") as temporary_dir:
        generation_overrides["output_path"] = str(Path(temporary_dir) / "generated.png")
        generated = _run_application(
            app,
            request,
            False,
            generation_overrides,
            copy_explicit_output=False,
        )
        if generated.status != "completed" or not generated.output_path:
            raise RuntimeError(
                "Generation did not produce an output image; post-processing was not started"
            )
        return app.process_file(
            generated.output_path,
            resize_preset=resize_preset,
            resize_dimensions=resize_dimensions,
            output_format=output_format,
            output_path=final_output_path,
            denoise_strength=denoise_strength,
        )


def _prompt_interpreter_model(
    models: Sequence[ModelInfo], configured_model: str, lang: str = DEFAULT_LANG
) -> str:
    if not models:
        if lang == "PL":
            raise RuntimeError(
                "Brak pobranych modeli LLM z obsługą chat. "
                "Lemonade nie udostępnia modelu do interpretacji poleceń."
            )
        raise RuntimeError(
            "No downloaded chat-capable LLM models found. "
            "Lemonade has no interpreter model available."
        )

    model_ids = [model.id for model in models]
    try:
        default_model = resolve_chat_model(
            ModelCatalog(models=tuple(models)), configured_model
        )
    except ValueError:
        default_model = model_ids[0]
    default_index = model_ids.index(default_model) + 1

    if lang == "PL":
        print("Dostępne modele LLM do interpretacji (pobrane, z obsługą chat):")
        for index, model_id in enumerate(model_ids, start=1):
            marker = " (domyślny)" if model_id == default_model else ""
            print(f"  {index}. {model_id}{marker}")
        print(
            "Uwaga: etykieta chat potwierdza obsługę API, "
            "ale nie gwarantuje jakości interpretacji w Image Agent."
        )
        prompt = f"Wybierz model LLM [{default_index}]: "
    else:
        print("Available downloaded chat-capable LLM interpreters:")
        for index, model_id in enumerate(model_ids, start=1):
            marker = " (default)" if model_id == default_model else ""
            print(f"  {index}. {model_id}{marker}")
        print(
            "Warning: the chat label confirms API support, "
            "but does not guarantee Image Agent interpretation quality."
        )
        prompt = f"Choose LLM model [{default_index}]: "

    answer = input(prompt).strip()
    if not answer:
        return default_model
    if answer in model_ids:
        return answer
    try:
        selected_index = int(answer) - 1
    except ValueError as exc:
        message = (
            "Nieprawidłowy wybór modelu LLM"
            if lang == "PL"
            else "Invalid LLM model selection"
        )
        raise ValueError(message) from exc
    if not 0 <= selected_index < len(model_ids):
        message = (
            "Nieprawidłowy wybór modelu LLM"
            if lang == "PL"
            else "Invalid LLM model selection"
        )
        raise ValueError(message)
    return model_ids[selected_index]


def _choose_generation_upscale(lang: str = DEFAULT_LANG) -> str | None:
    if lang == "EN":
        print("Upscaling:")
        print("  0. Disabled (0x) — default")
        print("  1. AI upscale 2x")
        print("  2. AI upscale 3x")
        print("  3. AI upscale 4x")
        print("  4. AI upscale 8x")
        print("  5. AI upscale 16x")
        print("  6. Custom factor")
        answer = input("Upscaling [0]: ").strip() or "0"
    else:
        print("Skalowanie:")
        print("  0. Wyłączone (0x) — domyślnie")
        print("  1. AI upscale 2x")
        print("  2. AI upscale 3x")
        print("  3. AI upscale 4x")
        print("  4. AI upscale 8x")
        print("  5. AI upscale 16x")
        print("  6. Własny mnożnik")
        answer = input("Skalowanie [0]: ").strip() or "0"

    if answer.casefold() in {"0", "0x"}:
        return None

    choices = {"1": "2x", "2": "3x", "3": "4x", "4": "8x", "5": "16x"}
    if answer == "6":
        prompt = (
            "Custom upscale factor (e.g. 5x or 5.5x): "
            if lang == "EN"
            else "Własny mnożnik (np. 5x lub 5.5x): "
        )
        answer = input(prompt).strip()
    elif answer in choices:
        answer = choices[answer]

    return str(upscale_preset_plan(answer)["preset"])


def _interactive_generation_wizard(
    app, dry_run: bool, initial_overrides: dict, lang: str = DEFAULT_LANG
):
    models = list(app.generation_models())
    if not models:
        raise RuntimeError(t("wizard.no_models", lang))

    print(t("wizard.choose_model", lang))
    for index, model in enumerate(models, start=1):
        print(f"  {index}. {model.id}")
    auto_index = len(models) + 1
    print(f"  {auto_index}. {t('wizard.auto', lang)}")

    selected_model = initial_overrides.get("model_id")
    if selected_model is None:
        if len(models) == 1:
            model = models[0]
            print(t("wizard.model_auto", lang, id=model.id))
        else:
            answer = input(t("wizard.model_prompt", lang, n=auto_index)).strip()
            if not answer or answer.casefold() == "auto" or answer == str(auto_index):
                selected_model = models[0].id
            else:
                try:
                    selected_index = int(answer) - 1
                except ValueError as exc:
                    raise ValueError(t("error.invalid_model_choice", lang)) from exc
                if not 0 <= selected_index < len(models):
                    raise ValueError(t("error.invalid_model_choice", lang))
                selected_model = models[selected_index].id
    model = (
        next((item for item in models if item.id == selected_model), None)
        if selected_model
        else models[0]
    )
    if model is None:
        raise ValueError(t("error.model_not_available", lang, id=selected_model))

    overrides = dict(initial_overrides)
    overrides["model_id"] = model.id
    declared = model.recipe_options
    parameter_specs = (
        ("width", "wizard.param.width", int),
        ("height", "wizard.param.height", int),
        ("steps", "wizard.param.steps", int),
        ("cfg_scale", "wizard.param.cfg_scale", float),
        ("seed", "wizard.param.seed", int),
    )
    for name, label_path, value_type in parameter_specs:
        if name not in declared:
            continue
        default = overrides.get(name, declared[name])
        if default is None:
            continue
        label = t(label_path, lang)
        value = _prompt_parameter(label, default, value_type, lang)
        overrides[name] = value

    resize_preset = _choose_generation_upscale(lang)
    processing_plan = None
    denoise_strength = 0.5
    if resize_preset is not None:
        processing_plan = app.validate_processing(
            resize_preset=resize_preset,
            output_format=None,
            denoise_strength=denoise_strength,
        )

    prompt = input(t("wizard.prompt", lang)).strip()
    if not prompt:
        raise ValueError(t("error.empty_prompt", lang))

    print(f"\n{t('wizard.summary', lang)}")
    print(f"  {t('wizard.summary_model', lang)}: {model.id}")
    if "width" in overrides and "height" in overrides:
        print(
            f"  {t('wizard.summary_size', lang)}: {overrides['width']}x{overrides['height']}"
        )
    for name, label_path, _ in parameter_specs[2:]:
        if name in overrides:
            print(f"  {t(label_path, lang)}: {overrides[name]}")
    scale_label = resize_preset or (
        "disabled (0x)" if lang == "EN" else "wyłączone (0x)"
    )
    print(f"  {'Upscaling' if lang == 'EN' else 'Skalowanie'}: {scale_label}")
    if processing_plan is not None:
        model_label = "AI model" if lang == "EN" else "Model AI"
        denoise_label = "Denoise strength" if lang == "EN" else "Siła odszumiania"
        print(f"  {model_label}: {processing_plan['upscale_model_id']}")
        print(f"  {denoise_label}: {denoise_strength}")
    print(f"  {t('wizard.summary_prompt', lang)}: {prompt}")
    answer = input(t("wizard.confirm", lang)).strip().casefold()
    if answer not in {"t", "tak", "y", "yes"}:
        print(t("wizard.cancelled", lang))
        return None

    if resize_preset is None or dry_run:
        return _run_application(app, prompt, dry_run, overrides)
    return _execute_generation_and_postprocess(
        app,
        prompt,
        overrides,
        resize_preset=resize_preset,
        resize_dimensions=None,
        output_format=None,
        denoise_strength=denoise_strength,
    )


def _prompt_parameter(
    label: str, default: Any, value_type: type, lang: str = DEFAULT_LANG
):
    answer = input(f"{label} [{default}]: ").strip()
    if not answer:
        return default
    try:
        value = value_type(answer)
    except ValueError as exc:
        raise ValueError(
            t("error.invalid_param_value", lang, label=label, answer=answer)
        ) from exc
    if value_type is int and value <= 0 and label != t("wizard.param.seed", lang):
        raise ValueError(t("error.param_must_be_positive", lang, label=label))
    if label == t("wizard.param.seed", lang) and value < 0:
        raise ValueError(t("error.seed_not_negative", lang))
    if label == t("wizard.param.cfg_scale", lang) and value < 0:
        raise ValueError(t("error.cfg_not_negative", lang))
    return value


def _prompt_model_selection(
    model_ids: list[str], lang: str = DEFAULT_LANG
) -> str | None:
    print(t("model_selection.available", lang))
    for index, model_id in enumerate(model_ids, start=1):
        print(f"  {index}. {model_id}")
    try:
        answer = input(t("model_selection.prompt", lang)).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    if answer in model_ids:
        return answer
    try:
        index = int(answer) - 1
    except ValueError:
        return None
    return model_ids[index] if 0 <= index < len(model_ids) else None


def _print_human_result(result, lang: str = DEFAULT_LANG) -> None:
    if result.status == "needs_selection":
        print(t("result.needs_selection", lang))
        for index, model_id in enumerate(result.available_models, start=1):
            print(f"  {index}. {model_id}")
        print(t("result.run_with_model", lang))
        return

    if result.status == "dry_run":
        print(f"{t('result.dry_run', lang)}: {result.operation}")
        print(f"{t('result.adapter', lang)}: {result.adapter_id}")
        if result.model_id:
            print(f"{t('result.model', lang)}: {result.model_id}")
        if result.output_path:
            print(f"{t('result.output', lang)}: {result.output_path}")
        intent = result.details.get("intent", {})
        requested = {
            name: intent[name]
            for name in ("width", "height", "steps", "cfg_scale", "seed")
            if intent.get(name) is not None
        }
        if requested:
            print(
                t("result.requested_params", lang)
                + ", ".join(f"{key}={value}" for key, value in requested.items())
            )
        if result.missing_fields:
            print(t("result.missing", lang) + ", ".join(result.missing_fields))
        else:
            print(t("result.required_complete", lang))
        return

    print(f"{t('result.completed', lang)}: {result.operation}")
    if result.output_path:
        print(f"{t('result.output', lang)}: {result.output_path}")
    if result.model_id:
        print(f"{t('result.model', lang)}: {result.model_id}")
    if result.details.get("generation_parameters"):
        params = result.details["generation_parameters"]
        print(
            t("result.generation_params", lang)
            + ", ".join(f"{key}={value}" for key, value in params.items())
        )
    for key, value in result.details.items():
        print(f"{key}: {value}")
