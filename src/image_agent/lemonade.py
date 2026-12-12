from __future__ import annotations

import base64
import json
import os
import re
import ssl
from collections.abc import Mapping
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from math import isfinite
from typing import Any, Protocol
from urllib.parse import urlsplit

from .config import AppConfig


class LemonadeAPIError(RuntimeError):
    def __init__(self, status_code: int, endpoint: str, detail: str) -> None:
        self.status_code = status_code
        self.endpoint = endpoint
        self.detail = detail
        super().__init__(f"Lemonade API {status_code} at {endpoint}: {detail}")


class LemonadeConnectionError(RuntimeError):
    """The configured Lemonade server could not be reached."""


class LemonadeProtocolError(RuntimeError):
    """Lemonade returned a response that violates the JSON API contract."""


class JsonTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        payload: Mapping[str, Any] | None,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
    ) -> tuple[int, bytes]: ...


class HttpClientTransport:
    """Small standard-library HTTP transport with separate connect/read timeouts."""

    def request(
        self,
        method: str,
        url: str,
        payload: Mapping[str, Any] | None,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
    ) -> tuple[int, bytes]:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Lemonade URL must be an absolute HTTP(S) URL")

        if parsed.scheme == "https":
            connection = HTTPSConnection(
                parsed.hostname,
                parsed.port,
                timeout=connect_timeout,
                context=ssl.create_default_context(),
            )
        else:
            connection = HTTPConnection(
                parsed.hostname,
                parsed.port,
                timeout=connect_timeout,
            )
        request_path = parsed.path or "/"
        if parsed.query:
            request_path += "?" + parsed.query
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            connection.request(method, request_path, body=body, headers=dict(headers))
            if connection.sock is not None:
                connection.sock.settimeout(read_timeout)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()


class LemonadeClient:
    GENERATION_OPTIONS = frozenset({
        "size", "n", "response_format", "steps", "cfg_scale", "seed", "sample_method",
    })
    UPSCALE_OPTIONS = frozenset({"upscale_factor"})

    def __init__(
        self,
        config: AppConfig | None = None,
        *,
        transport: JsonTransport | None = None,
        api_key: str | None = None,
    ) -> None:
        self.config = config or AppConfig.from_env()
        self._transport = transport or HttpClientTransport()
        self._api_key = api_key if api_key is not None else os.getenv("LEMONADE_API_KEY")

    def get_models(self) -> dict[str, Any]:
        return self._request("GET", "/v1/models")

    def unload_model(self, model_name: str) -> dict[str, Any]:
        """Unload one named model from Lemonade memory without deleting its files."""
        _require_non_empty_string(model_name, "model_name")
        try:
            return self._request("POST", "/v1/unload", {"model_name": model_name})
        except LemonadeAPIError as error:
            if error.status_code == 404:
                return {"status": "not_loaded", "model_name": model_name}
            raise

    def chat_completion(
        self,
        model: str,
        messages: list[Mapping[str, Any]],
        *,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        _require_non_empty_string(model, "model")
        if not isinstance(messages, list) or not messages:
            raise ValueError("messages must be a non-empty list")
        for index, message in enumerate(messages):
            if not isinstance(message, Mapping) or not isinstance(message.get("role"), str) or "content" not in message:
                raise ValueError(f"messages[{index}] must contain role and content")
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not isfinite(temperature)
            or not 0.0 <= temperature <= 2.0
        ):
            raise ValueError("temperature must be a finite number between 0 and 2")
        return self._request("POST", "/v1/chat/completions", {
            "model": model,
            "messages": [dict(message) for message in messages],
            "stream": False,
            "temperature": float(temperature),
        })

    def generate_image(
        self,
        model: str,
        prompt: str,
        options: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        _require_non_empty_string(model, "model")
        _require_non_empty_string(prompt, "prompt")
        normalized = _validate_options(options, self.GENERATION_OPTIONS, "generation")
        response_format = normalized.pop("response_format", "b64_json")
        if response_format != "b64_json":
            raise ValueError("response_format must be 'b64_json'")
        if "size" in normalized and (
            not isinstance(normalized["size"], str)
            or re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", normalized["size"]) is None
        ):
            raise ValueError("size must use WIDTHxHEIGHT notation")
        _positive_integer_option(normalized, "n")
        _positive_integer_option(normalized, "steps")
        _non_negative_number_option(normalized, "cfg_scale")
        _integer_option(normalized, "seed")
        if "sample_method" in normalized:
            _require_non_empty_string(normalized["sample_method"], "sample_method")
        return self._request(
            "POST",
            "/v1/images/generations",
            {
                "model": model,
                "prompt": prompt,
                **normalized,
                "response_format": "b64_json",
            },
            read_timeout=self.config.generation_read_timeout,
        )

    def upscale_image(
        self,
        model: str,
        png_bytes: bytes,
        options: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        _require_non_empty_string(model, "model")
        if not isinstance(png_bytes, bytes) or not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("upscale input must be PNG bytes")
        normalized = _validate_options(options, self.UPSCALE_OPTIONS, "upscale")
        _positive_number_option(normalized, "upscale_factor")
        return self._request("POST", "/v1/images/upscale", {
            "model": model,
            "image": base64.b64encode(png_bytes).decode("ascii"),
            **normalized,
        })

    def _request(
        self,
        method: str,
        endpoint: str,
        payload: Mapping[str, Any] | None = None,
        *,
        read_timeout: float | None = None,
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        url = self.config.lemonade_base_url.rstrip("/") + endpoint

        try:
            status, body = self._transport.request(
                method,
                url,
                payload,
                headers,
                self.config.connect_timeout,
                self.config.read_timeout if read_timeout is None else read_timeout,
            )
        except (OSError, TimeoutError, HTTPException) as exc:
            raise LemonadeConnectionError(f"Lemonade request {method} {endpoint} failed: {exc}") from exc

        if not isinstance(status, int) or not isinstance(body, bytes):
            raise LemonadeProtocolError("HTTP transport returned an invalid response tuple")
        if not 200 <= status < 300:
            detail = body.decode("utf-8", "replace")[:1000]
            if self._api_key:
                detail = detail.replace(self._api_key, "[REDACTED]")
            detail = re.sub(r"(?i)bearer\s+[^\s\"']+", "Bearer [REDACTED]", detail)
            raise LemonadeAPIError(status, endpoint, detail)
        try:
            decoded = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LemonadeProtocolError(f"Lemonade returned invalid JSON for {endpoint}") from exc
        if not isinstance(decoded, dict):
            raise LemonadeProtocolError(f"Lemonade response for {endpoint} must be a JSON object")
        return decoded


def _require_non_empty_string(value: Any, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _validate_options(
    options: Mapping[str, Any] | None,
    allowed: frozenset[str],
    operation: str,
) -> dict[str, Any]:
    if options is None:
        return {}
    if not isinstance(options, Mapping):
        raise TypeError(f"{operation} options must be an object")
    unknown = set(options) - allowed
    if unknown:
        raise ValueError(f"Unsupported {operation} option(s): {', '.join(sorted(unknown))}")
    return dict(options)


def _positive_integer_option(options: Mapping[str, Any], name: str) -> None:
    if name in options and (
        isinstance(options[name], bool) or not isinstance(options[name], int) or options[name] <= 0
    ):
        raise ValueError(f"{name} must be a positive integer")


def _integer_option(options: Mapping[str, Any], name: str) -> None:
    if name in options and (isinstance(options[name], bool) or not isinstance(options[name], int)):
        raise ValueError(f"{name} must be an integer")


def _positive_number_option(options: Mapping[str, Any], name: str) -> None:
    if name in options:
        value = options[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a positive finite number")


def _non_negative_number_option(options: Mapping[str, Any], name: str) -> None:
    if name in options:
        value = options[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a non-negative finite number")
