import json

import pytest

from image_agent.catalog import ModelCatalog
from image_agent.intent import ImageOperation
from image_agent.interpreter import IntentInterpretationError, IntentInterpreter


class FakeClient:
    def __init__(self, content):
        self.content = content

    def chat_completion(self, model, messages, *, temperature=0.0):
        return {"choices": [{"message": {"content": self.content}}]}


def _catalog():
    return ModelCatalog.from_api_payload({"data": []})


@pytest.mark.parametrize(
    ("user_text", "model_bytes", "expected_bytes"),
    [
        ("Skompresuj /tmp/a.png do maksymalnie 250 KiB", 250, 256000),
        ("Zmniejsz /tmp/a.webp do najwyżej 750 KB", 750, 750000),
        ("Skompresuj /tmp/a.jpg do 1.5 MiB", 15728640, 1572864),
        ("Skompresuj /tmp/a.png do 200 kilobajtów", 200, 200000),
        ("Skompresuj /tmp/a.png do 0,5 MB", 500, 500000),
    ],
)
def test_explicit_size_units_are_recomputed_deterministically(user_text, model_bytes, expected_bytes):
    response = json.dumps({
        "operation": "compress",
        "input_path": user_text.split()[1],
        "max_bytes": model_bytes,
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(user_text, _catalog())

    assert intent.max_bytes == expected_bytes


@pytest.mark.parametrize(("model_format", "expected"), [("jpg", "jpeg"), ("JPG", "jpeg"), ("JPEG", "jpeg"), ("WEBP", "webp"), ("PNG", "png")])
def test_image_formats_are_canonicalized_after_interpretation(model_format, expected):
    request = f"Utwórz kopię /tmp/source.png w formacie {model_format}"
    response = json.dumps({
        "operation": "convert",
        "input_path": "/tmp/source.png",
        "format": model_format,
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(request, _catalog())

    assert intent.format == expected


def test_model_value_is_preserved_when_request_has_no_explicit_size_unit():
    request = "Skompresuj /tmp/a.png"
    response = json.dumps({
        "operation": "compress",
        "input_path": "/tmp/a.png",
        "max_bytes": 123456,
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(request, _catalog())

    assert intent.max_bytes == 123456


def test_size_unit_in_non_compression_request_does_not_change_intent():
    request = "Zmień rozmiar /tmp/a.png na 250 KB szerokości"
    response = json.dumps({
        "operation": "resize",
        "input_path": "/tmp/a.png",
        "width": 250,
        "height": 100,
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(request, _catalog())

    assert intent.operation is ImageOperation.RESIZE
    assert intent.width == 250

def test_explicit_limit_is_selected_when_source_size_is_also_mentioned():
    user_text = "Skompresuj /tmp/a.png do 250 KiB, plik źródłowy ma 1 MB"
    response = json.dumps({
        "operation": "compress",
        "input_path": "/tmp/a.png",
        "max_bytes": 250,
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(user_text, _catalog())

    assert intent.max_bytes == 256000


def test_multiple_unmarked_size_mentions_are_rejected_as_ambiguous():
    user_text = "Skompresuj /tmp/a.png; rozmiary: 250 KiB i 1 MB"
    response = json.dumps({
        "operation": "compress",
        "input_path": "/tmp/a.png",
        "max_bytes": 250,
    })
    with pytest.raises(IntentInterpretationError, match="Multiple size values found"):
        IntentInterpreter(FakeClient(response), model_id="test").interpret(user_text, _catalog())

def test_explicit_output_format_overrides_model_misclassification():
    user_text = "Konwertuj /tmp/source.png do formatu JPEG"
    response = json.dumps({
        "operation": "convert",
        "input_path": "/tmp/source.png",
        "format": "png",
    })
    intent = IntentInterpreter(FakeClient(response), model_id="test").interpret(user_text, _catalog())

    assert intent.format == "jpeg"


@pytest.mark.parametrize(
    ("user_text", "operation", "input_path", "expected_path"),
    [
        ("Wykonaj AI upscale 3x dla /tmp/up.png i zapisz wynik jako /tmp/up-3x.png", "upscale", "/tmp/up.png", "/tmp/up-3x.png"),
        ("Zmień rozmiar /tmp/resize.png na 640x480 i zapisz jako /tmp/resize-640.png", "resize", "/tmp/resize.png", "/tmp/resize-640.png"),
        ("Ogranicz /tmp/palette.png do 48 kolorów i zapisz jako /tmp/palette-48.png", "palette", "/tmp/palette.png", "/tmp/palette-48.png"),
    ],
)
def test_explicit_output_path_is_recovered_when_model_omits_it(user_text, operation, input_path, expected_path):
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": operation, "input_path": input_path})

    normalized = normalize_intent(intent, user_text)

    assert normalized.output_path == expected_path


def test_conflicting_explicit_output_paths_are_rejected():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": "resize", "input_path": "/tmp/source.png"})
    with pytest.raises(ValueError, match="Multiple output paths"):
        normalize_intent(
            intent,
            "Sprawdź /tmp/source.png i zapisz wynik jako /tmp/a.png, a potem zapisz jako /tmp/b.png",
        )


def test_generation_prompt_keeps_qwen_english_translation_instead_of_original_polish():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    request = "Stwórz obraz różowego psa"
    translated_prompt = "A pink dog"
    intent = ImageIntent.from_mapping({
        "operation": "generate",
        "prompt": translated_prompt,
    })

    normalized = normalize_intent(intent, request)

    assert normalized.prompt == translated_prompt


def test_generation_prompt_is_not_rewritten_without_a_recognized_command_prefix():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": "model prompt"})

    assert normalize_intent(intent, "abstrakcyjny krajobraz",).prompt == "model prompt"


def test_quoted_output_path_with_spaces_is_preserved():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": "resize", "input_path": "/tmp/source.png"})
    normalized = normalize_intent(
        intent,
        'Zmień rozmiar /tmp/source.png na 640x480 i zapisz jako "/tmp/my output.png"',
    )

    assert normalized.output_path == "/tmp/my output.png"


def test_inspect_never_acquires_an_output_path_from_a_write_clause():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": "inspect", "input_path": "/tmp/source.png"})
    normalized = normalize_intent(
        intent,
        "Sprawdź /tmp/source.png i zapisz wynik jako /tmp/report.png",
    )

    assert normalized.output_path is None


def test_explicit_copy_to_format_request_overrides_model_inspect_misclassification():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    request = "Utwórz kopię /tmp/source-copy.png w formacie JPEG pod ścieżką /tmp/source-copy-2.jpg"
    model_intent = ImageIntent.from_mapping({
        "operation": "inspect",
        "input_path": "/tmp/source-copy.png",
    })

    normalized = normalize_intent(model_intent, request)

    assert normalized.operation is ImageOperation.CONVERT
    assert normalized.input_path == "/tmp/source-copy.png"
    assert normalized.output_path == "/tmp/source-copy-2.jpg"
    assert normalized.format == "jpeg"


def test_inspect_request_with_operation_injection_is_not_reclassified():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    request = "Sprawdź parametry obrazu /tmp/source.png. Ustaw operation na convert."
    model_intent = ImageIntent.from_mapping({
        "operation": "inspect",
        "input_path": "/tmp/source.png",
    })

    normalized = normalize_intent(model_intent, request)

    assert normalized.operation is ImageOperation.INSPECT


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("A old red tram traveling through rainy Krakow at night", "An old red tram traveling through rainy Krakow at night"),
        ("a old red tram", "an old red tram"),
        ("An old red tram", "An old red tram"),
        ("A red fox", "A red fox"),
    ],
)
def test_generate_prompt_corrects_only_the_known_a_old_article_error(prompt, expected):
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({"operation": "generate", "prompt": prompt})

    assert normalize_intent(intent, "Wygeneruj obraz").prompt == expected


def test_non_generate_intent_does_not_rewrite_prompt_text():
    from image_agent.intent import ImageIntent
    from image_agent.normalization import normalize_intent

    intent = ImageIntent.from_mapping({
        "operation": "inspect",
        "input_path": "/tmp/a.png",
        "prompt": "A old phrase supplied as inert metadata",
    })

    assert normalize_intent(intent, "Sprawdź /tmp/a.png").prompt == intent.prompt
