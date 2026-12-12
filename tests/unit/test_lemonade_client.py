import json

import pytest

from image_agent.config import AppConfig
from image_agent.lemonade import (
    LemonadeAPIError,
    LemonadeClient,
    LemonadeConnectionError,
    LemonadeProtocolError,
)


class FakeTransport:
    def __init__(self, status=200, body=None, error=None):
        self.status = status
        self.body = json.dumps(body if body is not None else {}).encode()
        self.error = error
        self.calls = []

    def request(self, method, url, payload, headers, connect_timeout, read_timeout):
        self.calls.append((method, url, payload, headers, connect_timeout, read_timeout))
        if self.error:
            raise self.error
        return self.status, self.body


def make_client(transport, api_key=None):
    config = AppConfig(
        lemonade_base_url="http://127.0.0.1:13305",
        interpreter_model="Qwen3-0.6B-GGUF",
        connect_timeout=3.0,
        read_timeout=90.0,
    )
    return LemonadeClient(config, transport=transport, api_key=api_key)


def test_get_models_uses_live_catalog_endpoint():
    transport = FakeTransport(body={"data": [{"id": "SD-Turbo"}]})

    result = make_client(transport).get_models()

    assert result == {"data": [{"id": "SD-Turbo"}]}
    method, url, payload, headers, connect_timeout, read_timeout = transport.calls[0]
    assert (method, url, payload) == ("GET", "http://127.0.0.1:13305/v1/models", None)
    assert headers["Accept"] == "application/json"
    assert "Content-Type" not in headers
    assert (connect_timeout, read_timeout) == (3.0, 90.0)


def test_unload_model_posts_named_model_to_lemonade_unload_endpoint():
    transport = FakeTransport(body={"status": "success", "model_name": "SD-Turbo"})

    result = make_client(transport).unload_model("SD-Turbo")

    assert result["status"] == "success"
    method, url, payload, *_ = transport.calls[0]
    assert (method, url, payload) == (
        "POST", "http://127.0.0.1:13305/v1/unload", {"model_name": "SD-Turbo"}
    )


def test_unload_model_treats_already_unloaded_model_as_successful_noop():
    transport = FakeTransport(status=404, body={"error": "model is not loaded"})

    result = make_client(transport).unload_model("SD-Turbo")

    assert result == {"status": "not_loaded", "model_name": "SD-Turbo"}


def test_chat_completion_posts_non_streaming_openai_messages():
    transport = FakeTransport(body={"choices": [{"message": {"content": "{}"}}]})
    messages = [{"role": "user", "content": "Zmień zdjęcie na kwadrat"}]

    result = make_client(transport).chat_completion("Qwen3-0.6B-GGUF", messages, temperature=0.0)

    assert result["choices"][0]["message"]["content"] == "{}"
    method, url, payload, headers, *_ = transport.calls[0]
    assert method == "POST"
    assert url.endswith("/v1/chat/completions")
    assert payload == {"model": "Qwen3-0.6B-GGUF", "messages": messages, "stream": False, "temperature": 0.0}
    assert headers["Content-Type"] == "application/json"
    assert transport.calls[0][-1] == 90.0


def test_generate_image_uses_only_documented_fields_and_b64_json():
    transport = FakeTransport(body={"data": [{"b64_json": "cG5n"}]})

    make_client(transport).generate_image(
        "SD-Turbo", "zamek na wzgórzu", {"size": "640x480", "steps": 4, "seed": 7}
    )

    payload = transport.calls[0][2]
    assert payload == {
        "model": "SD-Turbo",
        "prompt": "zamek na wzgórzu",
        "size": "640x480",
        "steps": 4,
        "seed": 7,
        "response_format": "b64_json",
    }
    assert transport.calls[0][-1] == 900.0


def test_upscale_image_posts_base64_png_and_factor_only_when_given():
    transport = FakeTransport(body={"data": [{"b64_json": "cG5n"}]})

    make_client(transport).upscale_image("RealESRGAN-x4plus", b"\x89PNG\r\n\x1a\nrest", {})

    payload = transport.calls[0][2]
    assert payload == {
        "model": "RealESRGAN-x4plus",
        "image": "iVBORw0KGgpyZXN0",
    }


def test_api_key_is_sent_only_when_configured():
    transport = FakeTransport(body={"data": []})

    make_client(transport, api_key="test-secret").get_models()

    assert transport.calls[0][3]["Authorization"] == "Bearer test-secret"


def test_http_errors_include_status_and_endpoint_without_auth_secret():
    transport = FakeTransport(status=500, body={"error": "backend failed"})
    client = make_client(transport, api_key="do-not-leak")

    with pytest.raises(LemonadeAPIError) as caught:
        client.get_models()

    assert caught.value.status_code == 500
    assert "/v1/models" in str(caught.value)
    assert "backend failed" in str(caught.value)
    assert "do-not-leak" not in str(caught.value)


def test_connection_failures_are_reported_without_retry():
    transport = FakeTransport(error=OSError("connection refused"))

    with pytest.raises(LemonadeConnectionError, match="connection refused"):
        make_client(transport).get_models()

    assert len(transport.calls) == 1


def test_invalid_json_response_raises_protocol_error():
    transport = FakeTransport()
    transport.body = b"not-json"

    with pytest.raises(LemonadeProtocolError):
        make_client(transport).get_models()


def test_rejects_unknown_generation_or_upscale_options_before_http_call():
    transport = FakeTransport()
    client = make_client(transport)

    with pytest.raises(ValueError, match="Unsupported"):
        client.generate_image("SD-Turbo", "prompt", {"negative_prompt": "text"})
    with pytest.raises(ValueError, match="Unsupported"):
        client.upscale_image("RealESRGAN-x4plus", b"\x89PNG\r\n\x1a\nrest", {"quality": 90})

    assert transport.calls == []

def test_generate_image_accepts_and_forwards_sd_cpp_sample_method():
    transport = FakeTransport(body={"data": [{"b64_json": "cG5n"}]})

    make_client(transport).generate_image(
        "SDXL-Base-1.0", "red apple", {"sample_method": "euler_a"}
    )

    payload = transport.calls[0][2]
    assert payload == {
        "model": "SDXL-Base-1.0",
        "prompt": "red apple",
        "sample_method": "euler_a",
        "response_format": "b64_json",
    }
