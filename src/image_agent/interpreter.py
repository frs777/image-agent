from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .catalog import ModelCatalog
from .config import AppConfig
from .intent import ImageIntent, ImageOperation
from .lemonade import LemonadeClient, RequestCancellation
from .normalization import normalize_intent


class IntentInterpretationError(ValueError):
    """The local model did not return a valid, safe image intent."""


class UnsafeIntentError(IntentInterpretationError):
    """The model returned an operation outside the agent's allowlist."""


class IntentInterpreter:
    MAX_ATTEMPTS = 2

    def __init__(
        self,
        client: LemonadeClient,
        model_id: str | None = None,
        prompt_path: str | Path | None = None,
    ) -> None:
        self._client = client
        self.model_id = model_id or AppConfig.from_env().interpreter_model
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ValueError("interpreter model_id must be a non-empty string")
        self._prompt_path = (
            Path(prompt_path)
            if prompt_path
            else (Path(__file__).parent / "prompts" / "intent_system.md")
        )
        self._generation_prompt_path = (
            Path(__file__).parent / "prompts" / "generation_system.md"
        )

    def translate_generation_prompt(
        self, user_text: str, *, image_model_id: str | None = None,
        cancellation: RequestCancellation | None = None,
    ) -> str:
        """Translate a GUI description into a prompt tuned to the selected image model."""
        if not isinstance(user_text, str) or not user_text.strip():
            raise ValueError("user_text must be a non-empty string")
        system_prompt = self._generation_prompt_path.read_text(encoding="utf-8")
        if image_model_id is not None:
            if not isinstance(image_model_id, str) or not image_model_id.strip():
                raise ValueError("image_model_id must be a non-empty string")
            system_prompt += "\n\n" + _generation_model_guidance(image_model_id)
        completion_options = {"temperature": 0.0}
        if cancellation is not None:
            completion_options["cancellation"] = cancellation
        response = self._client.chat_completion(
            self.model_id,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text.strip()},
            ],
            **completion_options,
        )
        translated = _extract_generation_prompt(_assistant_content(response))
        if not translated:
            raise IntentInterpretationError(
                "Generation translator returned an empty or invalid prompt"
            )
        return translated

    def interpret(self, user_text: str, catalog: ModelCatalog) -> ImageIntent:
        if not isinstance(user_text, str) or not user_text.strip():
            raise ValueError("user_text must be a non-empty string")
        if not isinstance(catalog, ModelCatalog):
            raise TypeError("catalog must be a ModelCatalog")

        system_prompt = self._prompt_path.read_text(encoding="utf-8")
        model_context = [
            {
                "id": model.id,
                "labels": list(model.labels),
                "downloaded": model.downloaded,
            }
            for model in catalog.models
        ]
        system_prompt += (
            "\n\nBieżący katalog Lemonade (wyłącznie kontekst; nie wybieraj modelu):\n"
            + json.dumps(model_context, ensure_ascii=False, separators=(",", ":"))
        )
        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text.strip()},
        ]

        intent: ImageIntent | None = None
        last_error: Exception | None = None
        last_content = ""
        for attempt in range(self.MAX_ATTEMPTS):
            response = self._client.chat_completion(
                self.model_id, messages, temperature=0.0
            )
            try:
                last_content = _assistant_content(response)
                payload = _extract_json_object(last_content)
                operation = payload.get("operation")
                allowed_operations = {item.value for item in ImageOperation}
                if operation is not None and operation not in allowed_operations:
                    raise UnsafeIntentError(
                        f"Unsupported image operation: {operation!r}"
                    )
                intent = ImageIntent.from_mapping(payload)
                _validate_explicit_references(intent, user_text)
                intent = normalize_intent(intent, user_text)
                break
            except UnsafeIntentError:
                raise
            except (
                IntentInterpretationError,
                TypeError,
                ValueError,
                json.JSONDecodeError,
            ) as exc:
                last_error = exc
                intent = None
                if attempt + 1 >= self.MAX_ATTEMPTS:
                    break
                messages.extend(
                    [
                        {
                            "role": "assistant",
                            "content": last_content
                            or "(brak poprawnej odpowiedzi JSON)",
                        },
                        {
                            "role": "user",
                            "content": (
                                "Poprzednia odpowiedź nie przeszła walidacji: "
                                f"{str(exc)[:300]}. Zachowaj pierwotne polecenie i zwróć poprawny JSON, "
                                "zawierający wyłącznie dozwolone pola. Nie dodawaj żadnych wyjaśnień."
                            ),
                        },
                    ]
                )

        if intent is None:
            raise IntentInterpretationError(
                f"Interpreter model {self.model_id} did not return a valid image intent after {self.MAX_ATTEMPTS} attempts: {last_error}"
            ) from last_error

        return intent


def _generation_model_guidance(model_id: str) -> str:
    """Keep prompt length and structure aligned with the selected SD-family model."""
    normalized = model_id.casefold()
    if "turbo" in normalized or normalized == "sd-turbo":
        return (
            f"Image model: {model_id}. TURBO PROMPT PROFILE: use a short subject-first "
            "phrase (about 5–15 words). Avoid long clauses, repeated tags, weights, and "
            "negative-prompt syntax. For a lone subject, add only: centered, fully visible, "
            "plain uncluttered background. Never invent visual attributes."
        )
    if "sdxl-base" in normalized:
        return (
            f"Image model: {model_id}. SDXL BASE PROMPT PROFILE: use one clear natural "
            "sentence (about 12–30 words). Subject first; then specified appearance, action, "
            "setting, and composition. Avoid tag piles and unsupported quality claims. For "
            "a lone subject, add only: centered, fully visible, plain uncluttered background. "
            "Never invent visual attributes."
        )
    return (
        f"Image model: {model_id}. Use a concise, grammatical, subject-first prompt. "
        "For a lone subject, add only neutral framing: centered, fully visible, plain "
        "uncluttered background. Never invent visual attributes."
    )


def _extract_generation_prompt(content: str) -> str:
    """Accept plain text, plain-text Markdown fences, and legacy prompt JSON."""
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1]).strip()
        else:
            text = "\n".join(lines[1:]).strip()

    if text.startswith("{"):
        payload = _extract_json_object(text)
        if set(payload) != {"prompt"}:
            raise IntentInterpretationError(
                "Generation translator must return only the prompt field"
            )
        value = payload.get("prompt")
        if not isinstance(value, str):
            raise IntentInterpretationError(
                "Generation translator returned an empty or invalid prompt"
            )
        return value.strip()

    return text.strip().strip(chr(92) + chr(34) + chr(39) + chr(96) + " ")


def _assistant_content(response: Mapping[str, Any]) -> str:
    if not isinstance(response, Mapping):
        raise IntentInterpretationError("chat completion response must be an object")
    choices = response.get("choices")
    if (
        not isinstance(choices, list)
        or not choices
        or not isinstance(choices[0], Mapping)
    ):
        raise IntentInterpretationError(
            "chat completion response has no assistant choice"
        )
    message = choices[0].get("message")
    if not isinstance(message, Mapping) or not isinstance(message.get("content"), str):
        raise IntentInterpretationError(
            "chat completion response has no text message content"
        )
    return message["content"]


def _extract_json_object(content: str) -> dict[str, Any]:
    if not isinstance(content, str) or not content.strip():
        raise IntentInterpretationError("model response is empty")
    text = content.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1]).strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = json.loads(_first_balanced_object(text))
    if not isinstance(parsed, dict):
        raise IntentInterpretationError("model response JSON must be an object")
    return parsed


def _first_balanced_object(text: str) -> str:
    start = text.find("{")
    if start < 0:
        raise IntentInterpretationError("model response contains no JSON object")

    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    raise IntentInterpretationError("model response contains an incomplete JSON object")


def _validate_explicit_references(intent: ImageIntent, user_text: str) -> None:
    for field_name in ("input_path", "output_path", "model_id"):
        value = getattr(intent, field_name)
        if value is not None and not _contains_literal_reference(value, user_text):
            raise IntentInterpretationError(
                f"model invented {field_name}; the exact value must appear in the user's request"
            )


def _contains_literal_reference(value: str, user_text: str) -> bool:
    token_pattern = rf"(?<![\w./-]){re.escape(value)}(?=$|[\s,;:!?)]|\.(?=\s|$))"
    return re.search(token_pattern, user_text) is not None
