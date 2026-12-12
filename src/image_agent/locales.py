"""Interfejs użytkownika image-agent w dwóch wersjach językowych: PL i EN.

Słownik LOCALES mapuje ścieżki kluczowe na teksty widoczne dla użytkownika.
Funkcja t(path, lang, **kwargs) zwraca tekst dla wybranego języka z
opcjonalnym formatowaniem placeholderów ({label}, {answer}, {id} itp.).

Machine-readable dane (JSON wyjścia, klucze result.details, nazwy flag
argparse) nie są tłumaczone — pozostają neutralne technicznie.
"""

from __future__ import annotations

DEFAULT_LANG = "PL"
SUPPORTED_LANGS = ("PL", "EN")

LOCALES: dict[str, dict] = {
    "PL": {
        "cli": {
            "description": "Lokalny agent do obsługi obrazów, niezależny od używanego modelu, zasilany przez Lemonade.",
            "epilog": 'Przykład: image-agent "Wygeneruj statek kosmiczny" --model SDXL-Turbo '
            "--width 512 --height 512 --steps 4",
            "help": {
                "usage": "użycie:",
                "positional_arguments": "Argumenty pozycyjne",
                "options": "Opcje",
                "help": "Pokaż tę pomoc i zakończ działanie",
                "request_id": "Identyfikator korelacyjny dołączany do odpowiedzi JSON (wymaga --json)",
                "text": "Zadanie obrazowe w języku naturalnym",
                "model": "Identyfikator pobranego modelu generowania obrazów w Lemonade.",
                "llm": "Nazwa lub początek identyfikatora pobranego modelu konwersacyjnego Lemonade używanego do interpretacji poleceń.",
                "list_llm": "Wyświetl pobrane modele konwersacyjne Lemonade i zakończ działanie.",
                "width": "Szerokość generowania w pikselach",
                "height": "Wysokość generowania w pikselach",
                "steps": "Liczba kroków generowania, jeśli obsługiwana przez model",
                "format": "Format obrazu wyjściowego (np. png, jpeg, webp); bez wartości wybór interaktywny.",
                "resize": "Lokalny Real-ESRGAN v3: bez powiększania (domyślnie) lub skalowanie AI 2x, 3x, 4x, 8x, 16x albo własny współczynnik.",
                "denoise_strength": "Siła odszumiania Real-ESRGAN v3 (0–1; domyślnie 0.5), wymaga -r",
                "cfg_scale": "Skala CFG, jeśli obsługiwana przez model",
                "seed": "Ziarno generowania, jeśli obsługiwane przez model",
                "output": "Jawna ścieżka pliku wyjściowego",
                "json": "Wypisz wynik maszynowo-czytelny",
                "dry_run": "Zinterpretuj i zaplanuj bez wykonywania operacji na obrazach",
                "lang": "Język interfejsu: PL lub EN",
            },
        },
        "error": {
            "both_request_and_text": "Podaj zadanie jako tekst pozycyjny lub z --request, nie oba naraz.",
            "width_height_together": "--width i --height muszą być podane razem.",
            "cfg_scale_negative": "--cfg-scale nie może być ujemne.",
            "json_requires_request": "--json wymaga argumentu zadania lub stdin potokowego.",
            "empty_request": "Zadanie w języku naturalnym nie może być puste.",
            "prefix": "ERROR: ",
            "invalid_model_choice": "Nieprawidłowy wybór modelu.",
            "model_not_available": "Model {id!r} nie jest dostępny w katalogu Lemonade.",
            "invalid_param_value": "Nieprawidłowa wartość parametru {label!r}: {answer!r}",
            "param_must_be_positive": "Parametr {label!r} musi być większy od zera.",
            "seed_not_negative": "Seed nie może być ujemny.",
            "cfg_not_negative": "CFG Scale nie może być ujemne.",
            "empty_prompt": "Prompt nie może być pusty.",
        },
        "wizard": {
            "no_models": "Brak pobranych modeli obsługujących generowanie obrazów.",
            "choose_model": "Wybierz model generowania:",
            "auto": "auto",
            "model_auto": "Model: {id} (auto)",
            "model_prompt": "Model [{n}]: ",
            "param": {
                "width": "Szerokość",
                "height": "Wysokość",
                "steps": "Liczba kroków",
                "cfg_scale": "CFG Scale",
                "seed": "Seed",
            },
            "prompt": "Prompt: ",
            "summary": "Podsumowanie:",
            "summary_model": "Model",
            "summary_size": "Rozmiar",
            "summary_prompt": "Prompt",
            "confirm": "Czy rozpocząć generowanie? [t/N]: ",
            "cancelled": "Generowanie anulowane.",
        },
        "model_selection": {
            "available": "Dostępne modele generowania:",
            "prompt": "Wybierz numer lub wpisz ID modelu: ",
        },
        "result": {
            "needs_selection": "Wymagany wybór modelu generującego:",
            "run_with_model": "Uruchom ponownie z opcją --model ID.",
            "dry_run": "DRY RUN",
            "adapter": "Adapter",
            "model": "Model",
            "output": "Output",
            "requested_params": "Requested parameters: ",
            "missing": "Missing: ",
            "required_complete": "Required parameters: complete",
            "completed": "Completed",
            "generation_params": "Generation parameters: ",
        },
    },
    "EN": {
        "cli": {
            "description": "Local model-agnostic image agent powered by Lemonade.",
            "epilog": 'Example: image-agent "Generate a spaceship" --model SDXL-Turbo '
            "--width 512 --height 512 --steps 4",
            "help": {
                "usage": "usage:",
                "positional_arguments": "positional arguments",
                "options": "options",
                "help": "show this help message and exit",
                "request_id": "Correlation ID echoed in JSON responses (requires --json)",
                "text": "Natural-language image task",
                "model": "Explicit downloaded Lemonade image model ID",
                "llm": "Name or ID prefix of a downloaded Lemonade chat model used by the interpreter",
                "list_llm": "List downloaded Lemonade models marked as chat and exit",
                "width": "Generation width in pixels",
                "height": "Generation height in pixels",
                "steps": "Generation steps, if supported by the model",
                "format": "Output image format (e.g. png, jpeg, webp); without a value, choose interactively",
                "resize": "Local Real-ESRGAN v3: 0x (no upscaling, default), 2x, 3x, 4x, 8x, 16x or a custom factor",
                "denoise_strength": "Real-ESRGAN v3 denoise strength (0–1; default 0.5), requires -r",
                "cfg_scale": "CFG scale, if supported by the model",
                "seed": "Generation seed, if supported by the model",
                "output": "Explicit output file path",
                "json": "Print machine-readable result",
                "dry_run": "Interpret and route without executing image operations",
                "lang": "Interface language: PL or EN",
            },
        },
        "error": {
            "both_request_and_text": "Provide the request as positional text or with --request, not both.",
            "width_height_together": "--width and --height must be provided together.",
            "cfg_scale_negative": "--cfg-scale cannot be negative.",
            "json_requires_request": "--json requires a request argument or piped stdin.",
            "empty_request": "the natural-language request cannot be empty.",
            "prefix": "ERROR: ",
            "invalid_model_choice": "Invalid model choice.",
            "model_not_available": "Model {id!r} is not available in the Lemonade catalog.",
            "invalid_param_value": "Invalid value for parameter {label!r}: {answer!r}",
            "param_must_be_positive": "Parameter {label!r} must be greater than zero.",
            "seed_not_negative": "Seed cannot be negative.",
            "cfg_not_negative": "CFG Scale cannot be negative.",
            "empty_prompt": "Prompt cannot be empty.",
        },
        "wizard": {
            "no_models": "No downloaded models supporting image generation found.",
            "choose_model": "Choose image generation model:",
            "auto": "auto",
            "model_auto": "Model: {id} (auto)",
            "model_prompt": "Model [{n}]: ",
            "param": {
                "width": "Width",
                "height": "Height",
                "steps": "Steps",
                "cfg_scale": "CFG Scale",
                "seed": "Seed",
            },
            "prompt": "Prompt: ",
            "summary": "Summary:",
            "summary_model": "Model",
            "summary_size": "Size",
            "summary_prompt": "Prompt",
            "confirm": "Start generation? [y/N]: ",
            "cancelled": "Generation cancelled.",
        },
        "model_selection": {
            "available": "Available generation models:",
            "prompt": "Select number or enter model ID: ",
        },
        "result": {
            "needs_selection": "Generation model selection required:",
            "run_with_model": "Run again with --model ID.",
            "dry_run": "DRY RUN",
            "adapter": "Adapter",
            "model": "Model",
            "output": "Output",
            "requested_params": "Requested parameters: ",
            "missing": "Missing: ",
            "required_complete": "Required parameters: complete",
            "completed": "Completed",
            "generation_params": "Generation parameters: ",
        },
    },
}


def t(path: str, lang: str = DEFAULT_LANG, **kwargs) -> str:
    """Zwraca tekst dla ścieżki kluczowej i wybranego języka.

    Placeholdery {nazwa} w tekście są formatowane przez kwargs.
    Gdy klucz nie zostanie znaleziony, zwracany jest sam klucz (fallback).
    """
    table = LOCALES.get(lang, LOCALES[DEFAULT_LANG])
    for part in path.split("."):
        if not isinstance(table, dict):
            break
        table = table.get(part, {})
    if isinstance(table, str):
        return table.format(**kwargs) if kwargs else table
    return path
