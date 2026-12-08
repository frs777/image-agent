from __future__ import annotations

import re
from dataclasses import replace
from decimal import ROUND_FLOOR, Decimal, InvalidOperation

from .intent import ImageIntent, ImageOperation

_SIZE_PATTERN = re.compile(
    r"(?<![\w/.,])(?:(?P<cue>(?:do\s+)?(?:maksymalnie\s+|najwyżej\s+|"
    r"nie\s+więcej\s+niż\s+)?|max(?:imum)?\s+|limit(?:em)?\s+))?"
    r"(?P<value>\d+(?:[.,]\d+)?)\s*"
    r"(?P<unit>kib|mib|gib|kb|mb|gb|b|bytes?|"
    r"kilobajt(?:y|ów|a|u)?|megabajt(?:y|ów|a|u)?|gigabajt(?:y|ów|a|u)?|"
    r"bajt(?:y|ów|a|u)?)(?!\w)",
    re.IGNORECASE,
)

_UNIT_MULTIPLIERS = {
    "b": 1,
    "byte": 1,
    "bytes": 1,
    "bajt": 1,
    "bajta": 1,
    "bajty": 1,
    "bajtów": 1,
    "bajtu": 1,
    "kb": 1_000,
    "kilobajt": 1_000,
    "kilobajta": 1_000,
    "kilobajty": 1_000,
    "kilobajtów": 1_000,
    "kilobajtu": 1_000,
    "kib": 1_024,
    "mb": 1_000_000,
    "megabajt": 1_000_000,
    "megabajta": 1_000_000,
    "megabajty": 1_000_000,
    "megabajtów": 1_000_000,
    "megabajtu": 1_000_000,
    "mib": 1_048_576,
    "gb": 1_000_000_000,
    "gigabajt": 1_000_000_000,
    "gigabajta": 1_000_000_000,
    "gigabajty": 1_000_000_000,
    "gigabajtów": 1_000_000_000,
    "gigabajtu": 1_000_000_000,
    "gib": 1_073_741_824,
}

_FORMAT_ALIASES = {
    "jpg": "jpeg",
    "jpe": "jpeg",
    "jpeg": "jpeg",
    "png": "png",
    "webp": "webp",
}
_A_OLD_ARTICLE_PATTERN = re.compile(r"\ba(?P<space>\s+)(?=old(?:\b|-))", re.IGNORECASE)


def _normalize_generate_prompt(prompt: str) -> str:
    """Correct the unambiguous English article error emitted as `a old`."""
    def replace_article(match: re.Match[str]) -> str:
        article = match.group(0).strip()
        corrected = "An" if article[:1].isupper() else "an"
        return corrected + match.group("space")

    return _A_OLD_ARTICLE_PATTERN.sub(replace_article, prompt)


_FORMAT_PATTERN = re.compile(
    r"(?<![\w/.-])(?:do\s+formatu|w\s+formacie|format(?:u)?|jako|na|do)\s*"
    r"(?P<format>png|jpe?g|webp)\b",
    re.IGNORECASE,
)


def normalize_intent(intent: ImageIntent, user_text: str) -> ImageIntent:
    """Apply deterministic corrections only where the request supplies exact data."""
    changes: dict[str, object] = {}
    operation = intent.operation

    explicit_formats = {
        _FORMAT_ALIASES[match.group("format").casefold()]
        for match in _FORMAT_PATTERN.finditer(user_text)
    }
    explicit_output = _explicit_output_path(user_text)

    # A request to create a copy in an explicitly named format and destination
    # is unambiguously a conversion, even if the small LLM labels it as inspect.
    if (
        operation is ImageOperation.INSPECT
        and intent.input_path is not None
        and re.search(r"\b(?:utwórz|utworz|zrób|zrob)\s+kopi(?:ę|e)\b", user_text, re.IGNORECASE)
        and len(explicit_formats) == 1
        and explicit_output is not None
    ):
        operation = ImageOperation.CONVERT
        changes["operation"] = operation

    if operation is not ImageOperation.INSPECT and explicit_output is not None:
        changes["output_path"] = explicit_output

    if operation is ImageOperation.CONVERT:
        if len(explicit_formats) > 1:
            raise ValueError("Multiple output formats found; conversion format needs clarification")
        if explicit_formats:
            changes["format"] = explicit_formats.pop()
        elif intent.format is not None:
            normalized_format = _FORMAT_ALIASES.get(intent.format.strip().casefold())
            if normalized_format is not None:
                changes["format"] = normalized_format
    elif intent.format is not None:
        normalized_format = _FORMAT_ALIASES.get(intent.format.strip().casefold())
        if normalized_format is not None:
            changes["format"] = normalized_format

    if intent.operation is ImageOperation.COMPRESS:
        explicit_limit = _explicit_size_limit(user_text)
        if explicit_limit is not None:
            changes["max_bytes"] = explicit_limit

    if operation is ImageOperation.GENERATE and intent.prompt is not None:
        normalized_prompt = _normalize_generate_prompt(intent.prompt)
        if normalized_prompt != intent.prompt:
            changes["prompt"] = normalized_prompt

    return replace(intent, **changes) if changes else intent


def _explicit_size_limit(user_text: str) -> int | None:
    matches = list(_SIZE_PATTERN.finditer(user_text))
    marked_matches = [match for match in matches if match.group("cue")]
    if len(marked_matches) == 1:
        match = marked_matches[0]
    elif len(marked_matches) > 1 or len(matches) > 1:
        raise ValueError("Multiple size values found; compression limit needs clarification")
    elif matches:
        match = matches[0]
    else:
        return None
    try:
        value = Decimal(match.group("value").replace(",", "."))
    except InvalidOperation:
        return None

    multiplier = _UNIT_MULTIPLIERS[match.group("unit").casefold()]
    byte_count = int((value * multiplier).to_integral_value(rounding=ROUND_FLOOR))
    if byte_count <= 0:
        raise ValueError("Explicit compression limit must be at least one byte")
    return byte_count


_OUTPUT_CUE_PATTERN = re.compile(
    r"(?<!\w)(?:i\s+)?(?:zapisz(?:\s+(?:wynik|plik|obraz))?\s+(?:jako|do)|"
    r"wyeksportuj(?:\s+wynik)?\s+(?:jako|do)|pod\s+ścieżką)\s*",
    re.IGNORECASE,
)
_OUTPUT_PATH_PATTERN = re.compile(
    r"""^(?:"(?P<double>[^"]+)"|'(?P<single>[^']+)'|(?P<plain>(?:~?/|\.{1,2}/)[^\s,;]+))"""
)

def _explicit_output_path(user_text: str) -> str | None:
    paths: list[str] = []
    for cue in _OUTPUT_CUE_PATTERN.finditer(user_text):
        candidate = user_text[cue.end():].lstrip()
        match = _OUTPUT_PATH_PATTERN.match(candidate)
        if match is None:
            continue
        path = next(value for value in match.groupdict().values() if value is not None)
        path = path.rstrip(").!?")
        if path:
            paths.append(path)

    unique_paths = list(dict.fromkeys(paths))
    if len(unique_paths) > 1:
        raise ValueError("Multiple output paths found; destination needs clarification")
    return unique_paths[0] if unique_paths else None
