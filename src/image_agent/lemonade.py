from __future__ import annotations

import base64
import json
import os
import re
import socket
import ssl
import time
from collections.abc import Mapping
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from math import isfinite
from threading import Event, Lock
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


class LemonadeRequestCancelled(RuntimeError):
    """An in-flight Lemonade HTTP request was cancelled by the caller."""


class RequestCancellation:
    """Thread-safe cancellation handle for one active Lemonade HTTP request."""

    def __init__(self) -> None:
        self._event = Event()
        self._lock = Lock()
        self._connection: HTTPConnection | HTTPSConnection | None = None

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(timeout)

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            connection = self._connection
            if connection is None:
                return
            sock = connection.sock
            if sock is not None:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            connection.close()

    def attach(self, connection: HTTPConnection | HTTPSConnection) -> bool:
        with self._lock:
            if self._event.is_set():
                return False
            self._connection = connection
            return True

    def detach(self, connection: HTTPConnection | HTTPSConnection) -> None:
        with self._lock:
            if self._connection is connection:
                self._connection = None


class JsonTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        payload: Mapping[str, Any] | None,
        headers: Mapping[str, str],
        connect_timeout: float,
        read_timeout: float,
        *,
        cancellation: RequestCancellation | None = None,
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
        *,
        cancellation: RequestCancellation | None = None,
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
            if cancellation is not None and not cancellation.attach(connection):
                raise LemonadeRequestCancelled("Lemonade request cancelled before it started")
            connection.request(method, request_path, body=body, headers=dict(headers))
            if cancellation is not None and cancellation.cancelled:
                raise LemonadeRequestCancelled("Lemonade request cancelled")
            if connection.sock is not None:
                connection.sock.settimeout(read_timeout)
            response = connection.getresponse()
            body_bytes = response.read()
            if cancellation is not None and cancellation.cancelled:
                raise LemonadeRequestCancelled("Lemonade request cancelled")
            return response.status, body_bytes
        except (OSError, TimeoutError, HTTPException) as exc:
            if cancellation is not None and cancellation.cancelled:
                raise LemonadeRequestCancelled("Lemonade request cancelled") from exc
            raise
        finally:
            if cancellation is not None:
                cancellation.detach(connection)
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

    def get_models(
        self, *, cancellation: RequestCancellation | None = None
    ) -> dict[str, Any]:
        return self._request("GET", "/v1/models", cancellation=cancellation)

    def load_model(self, model_name: str) -> dict[str, Any]:
        """Load a registered model into Lemonade memory without changing its saved options."""
        _require_non_empty_string(model_name, "model_name")
        return self._request("POST", "/v1/load", {"model_name": model_name})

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
        cancellation: RequestCancellation | None = None,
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
        }, cancellation=cancellation)

    def generate_image(
        self,
        model: str,
        prompt: str,
        options: Mapping[str, Any] | None = None,
        *,
        cancellation: RequestCancellation | None = None,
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
            cancellation=cancellation,
        )

    def generate_image_async(
        self,
        model: str,
        prompt: str,
        options: Mapping[str, Any] | None = None,
        *,
        cancellation: RequestCancellation,
    ) -> dict[str, Any]:
        """Generate through sd-server's native cancellable image-job API."""
        _require_non_empty_string(model, "model")
        _require_non_empty_string(prompt, "prompt")
        if not isinstance(cancellation, RequestCancellation):
            raise TypeError("cancellation must be a RequestCancellation")
        normalized = _validate_options(options, self.GENERATION_OPTIONS, "generation")
        response_format = normalized.pop("response_format", "b64_json")
        if response_format != "b64_json":
            raise ValueError("response_format must be 'b64_json'")
        size = normalized.pop("size", None)
        width = height = None
        if size is not None:
            if not isinstance(size, str) or re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", size) is None:
                raise ValueError("size must use WIDTHxHEIGHT notation")
            width, height = (int(value) for value in size.split("x", 1))
        _positive_integer_option(normalized, "n")
        _positive_integer_option(normalized, "steps")
        _non_negative_number_option(normalized, "cfg_scale")
        _integer_option(normalized, "seed")
        if "sample_method" in normalized:
            _require_non_empty_string(normalized["sample_method"], "sample_method")

        def find_loaded_model() -> dict[str, Any] | None:
            health = self._request("GET", "/v1/health")
            loaded_models = health.get("all_models_loaded", [])
            if not isinstance(loaded_models, list):
                raise LemonadeProtocolError("Lemonade health response has no loaded-model list")
            return next((
                item for item in loaded_models
                if isinstance(item, dict) and item.get("model_name") == model
            ), None)

        loaded_model = find_loaded_model()
        if loaded_model is None:
            self.load_model(model)
        backend_deadline = time.monotonic() + 30.0
        backend_url = None
        while time.monotonic() < backend_deadline:
            if cancellation.cancelled:
                raise LemonadeRequestCancelled("Image generation cancelled before submission")
            if loaded_model is not None and loaded_model.get("recipe") != "sd-cpp":
                raise LemonadeProtocolError(
                    f"Loaded model {model!r} is not served by the sd-cpp backend"
                )
            candidate_url = loaded_model.get("backend_url") if loaded_model else None
            if isinstance(candidate_url, str) and candidate_url.startswith(("http://", "https://")):
                backend_url = candidate_url
                break
            time.sleep(0.2)
            loaded_model = find_loaded_model()
        if backend_url is None:
            raise LemonadeProtocolError(
                f"Lemonade did not expose a backend URL for loaded image model {model!r}"
            )

        backend_root = backend_url.rstrip("/")
        for suffix in ("/sdcpp/v1", "/v1"):
            if backend_root.endswith(suffix):
                backend_root = backend_root[:-len(suffix)]
                break
        capabilities_url = backend_root + "/sdcpp/v1/capabilities"
        capabilities = self._request_url(
            "GET", capabilities_url, endpoint="/sdcpp/v1/capabilities",
            include_api_key=False,
        )
        supported_modes = capabilities.get("supported_modes", [])
        features_by_mode = capabilities.get("features_by_mode", {})
        image_features = features_by_mode.get("img_gen", {}) if isinstance(features_by_mode, dict) else {}
        if (
            not isinstance(supported_modes, list)
            or "img_gen" not in supported_modes
            or not isinstance(image_features, dict)
            or image_features.get("cancel_generating") is not True
        ):
            raise LemonadeProtocolError(
                "The loaded sd-server does not advertise cancellable image generation"
            )

        native_payload: dict[str, Any] = {"prompt": prompt, "output_format": "png"}
        if width is not None and height is not None:
            native_payload.update({"width": width, "height": height})
        if "n" in normalized:
            native_payload["batch_count"] = normalized["n"]
        if "seed" in normalized:
            native_payload["seed"] = normalized["seed"]
        sample_params: dict[str, Any] = {}
        if "steps" in normalized:
            sample_params["sample_steps"] = normalized["steps"]
        if "sample_method" in normalized:
            sample_params["sample_method"] = normalized["sample_method"]
        if "cfg_scale" in normalized:
            sample_params["guidance"] = {"txt_cfg": normalized["cfg_scale"]}
        if sample_params:
            native_payload["sample_params"] = sample_params
        if cancellation.cancelled:
            raise LemonadeRequestCancelled("Image generation cancelled before submission")

        jobs_url = backend_root + "/sdcpp/v1/jobs"
        submission = self._request_url(
            "POST", backend_root + "/sdcpp/v1/img_gen",
            endpoint="/sdcpp/v1/img_gen", payload=native_payload,
            include_api_key=False,
        )
        job_id = submission.get("id")
        if not isinstance(job_id, str) or re.fullmatch(r"[A-Za-z0-9_-]+", job_id) is None:
            raise LemonadeProtocolError("sd-server did not return an image job id")
        job_url = jobs_url + "/" + job_id
        generation_deadline = time.monotonic() + self.config.generation_read_timeout

        while True:
            if cancellation.cancelled:
                self._cancel_native_image_job(job_url)
                raise LemonadeRequestCancelled("Image generation cancelled by user")
            if time.monotonic() >= generation_deadline:
                raise LemonadeConnectionError("sd-server image generation exceeded its timeout")
            try:
                job = self._request_url(
                    "GET", job_url, endpoint="/sdcpp/v1/jobs/{id}",
                    cancellation=cancellation, include_api_key=False,
                )
            except LemonadeRequestCancelled:
                self._cancel_native_image_job(job_url)
                raise LemonadeRequestCancelled("Image generation cancelled by user")

            status = job.get("status")
            if status == "completed":
                result = job.get("result")
                images = result.get("images") if isinstance(result, dict) else None
                if not isinstance(images, list) or not images or not isinstance(images[0], dict):
                    raise LemonadeProtocolError("sd-server completed the job without an image result")
                if not isinstance(images[0].get("b64_json"), str):
                    raise LemonadeProtocolError("sd-server image result has no b64_json payload")
                return {"created": job.get("created"), "data": images}
            if status == "cancelled":
                raise LemonadeRequestCancelled("Image generation was cancelled by sd-server")
            if status == "failed":
                error = job.get("error")
                detail = error.get("message") if isinstance(error, dict) else str(error or "unknown error")
                raise LemonadeProtocolError(f"sd-server image generation failed: {detail}")
            cancellation.wait(0.2)

    def _cancel_native_image_job(self, job_url: str) -> None:
        cancel_url = job_url + "/cancel"
        try:
            self._request_url(
                "POST", cancel_url, endpoint="/sdcpp/v1/jobs/{id}/cancel",
                read_timeout=5.0, include_api_key=False,
            )
        except LemonadeAPIError as error:
            if error.status_code != 409:
                raise
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            job = self._request_url(
                "GET", job_url, endpoint="/sdcpp/v1/jobs/{id}",
                read_timeout=5.0, include_api_key=False,
            )
            if job.get("status") in {"cancelled", "completed", "failed"}:
                return
            time.sleep(0.2)
        raise LemonadeProtocolError(
            "sd-server did not confirm cancellation within 30 seconds"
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
        cancellation: RequestCancellation | None = None,
    ) -> dict[str, Any]:
        url = self.config.lemonade_base_url.rstrip("/") + endpoint
        return self._request_url(
            method, url, endpoint=endpoint, payload=payload,
            read_timeout=read_timeout, cancellation=cancellation,
        )

    def _request_url(
        self,
        method: str,
        url: str,
        *,
        endpoint: str,
        payload: Mapping[str, Any] | None = None,
        read_timeout: float | None = None,
        cancellation: RequestCancellation | None = None,
        include_api_key: bool = True,
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        if include_api_key and self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        try:
            status, body = self._transport.request(
                method, url, payload, headers, self.config.connect_timeout,
                self.config.read_timeout if read_timeout is None else read_timeout,
                cancellation=cancellation,
            )
        except LemonadeRequestCancelled:
            raise
        except (OSError, TimeoutError, HTTPException) as exc:
            raise LemonadeConnectionError(
                f"HTTP request {method} {endpoint} failed: {exc}"
            ) from exc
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
            raise LemonadeProtocolError(
                f"Lemonade returned invalid JSON for {endpoint}"
            ) from exc
        if not isinstance(decoded, dict):
            raise LemonadeProtocolError(
                f"Lemonade response for {endpoint} must be a JSON object"
            )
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
