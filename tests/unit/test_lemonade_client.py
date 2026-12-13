import json

import pytest

from image_agent.config import AppConfig
from image_agent.lemonade import (
    LemonadeAPIError,
    LemonadeClient,
    LemonadeConnectionError,
    LemonadeProtocolError,
    LemonadeRequestCancelled,
    RequestCancellation,
)


class FakeTransport:
    def __init__(self, status=200, body=None, error=None):
        self.status = status
        self.body = json.dumps(body if body is not None else {}).encode()
        self.error = error
        self.calls = []

    def request(self, method, url, payload, headers, connect_timeout, read_timeout, *, cancellation=None):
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


def test_http_transport_cancels_the_active_request_by_closing_its_socket():
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from image_agent.lemonade import (
        HttpClientTransport,
        LemonadeRequestCancelled,
        RequestCancellation,
    )

    request_started = threading.Event()
    release_server = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            request_started.set()
            release_server.wait(3)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b"{}")
            except OSError:
                pass

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    cancellation = RequestCancellation()
    result = []

    def send_request():
        try:
            HttpClientTransport().request(
                "POST", f"http://127.0.0.1:{server.server_port}/generate", {},
                {"Content-Type": "application/json"}, 1.0, 5.0,
                cancellation=cancellation,
            )
        except LemonadeRequestCancelled as error:
            result.append(error)

    request_thread = threading.Thread(target=send_request, daemon=True)
    try:
        request_thread.start()
        assert request_started.wait(2)
        cancellation.cancel()
        request_thread.join(1)
        assert not request_thread.is_alive(), "cancel did not unblock the HTTP response read"
        assert len(result) == 1
        assert isinstance(result[0], LemonadeRequestCancelled)
    finally:
        release_server.set()
        server.shutdown()
        server.server_close()
        server_thread.join(1)


class SequenceTransport:
    def __init__(self, responses, after_response=None):
        self.responses = list(responses)
        self.after_response = after_response
        self.calls = []

    def request(self, method, url, payload, headers, connect_timeout, read_timeout, *, cancellation=None):
        self.calls.append((method, url, payload, cancellation))
        if cancellation is not None and cancellation.cancelled:
            raise LemonadeRequestCancelled("cancelled")
        status, body = self.responses.pop(0)
        if self.after_response is not None:
            self.after_response(method, url, body)
        return status, json.dumps(body).encode()


def _native_generation_responses(*job_statuses):
    return [
        (200, {"all_models_loaded": []}),
        (200, {"status": "success", "model_name": "SD-Turbo"}),
        (200, {"all_models_loaded": [{
            "model_name": "SD-Turbo", "recipe": "sd-cpp",
            "backend_url": "http://127.0.0.1:8002",
        }]}),
        (200, {"supported_modes": ["img_gen"], "features_by_mode": {
            "img_gen": {"cancel_generating": True},
        }}),
        (202, {"id": "job-1", "status": "queued"}),
        *job_statuses,
    ]


def test_generate_image_async_uses_native_job_api_and_returns_openai_shape():
    transport = SequenceTransport(_native_generation_responses((200, {
        "id": "job-1", "kind": "img_gen", "status": "completed",
        "result": {"output_format": "png", "images": [{"index": 0, "b64_json": "cG5n"}]},
    })))
    cancellation = RequestCancellation()

    result = make_client(transport).generate_image_async(
        "SD-Turbo", "zamek na wzgórzu",
        {"size": "640x480", "steps": 4, "cfg_scale": 1.0, "seed": 7},
        cancellation=cancellation,
    )

    assert result["data"] == [{"index": 0, "b64_json": "cG5n"}]
    assert [call[:2] for call in transport.calls] == [
        ("GET", "http://127.0.0.1:13305/v1/health"),
        ("POST", "http://127.0.0.1:13305/v1/load"),
        ("GET", "http://127.0.0.1:13305/v1/health"),
        ("GET", "http://127.0.0.1:8002/sdcpp/v1/capabilities"),
        ("POST", "http://127.0.0.1:8002/sdcpp/v1/img_gen"),
        ("GET", "http://127.0.0.1:8002/sdcpp/v1/jobs/job-1"),
    ]
    native_payload = transport.calls[4][2]
    assert native_payload == {
        "prompt": "zamek na wzgórzu",
        "width": 640,
        "height": 480,
        "seed": 7,
        "sample_params": {
            "sample_steps": 4,
            "guidance": {"txt_cfg": 1.0},
        },
        "output_format": "png",
    }


def test_generate_image_async_sends_cancel_and_waits_for_backend_confirmation():
    cancellation = RequestCancellation()

    def cancel_after_first_poll(method, url, _body):
        if method == "GET" and url.endswith("/sdcpp/v1/jobs/job-1"):
            cancellation.cancel()

    transport = SequenceTransport(_native_generation_responses(
        (200, {"id": "job-1", "status": "generating"}),
        (200, {"id": "job-1", "status": "generating", "cancel_requested": True}),
        (200, {"id": "job-1", "status": "cancelled", "result": None}),
    ), after_response=cancel_after_first_poll)

    with pytest.raises(LemonadeRequestCancelled):
        make_client(transport).generate_image_async(
            "SD-Turbo", "zamek na wzgórzu", cancellation=cancellation
        )

    assert any(
        method == "POST" and url.endswith("/sdcpp/v1/jobs/job-1/cancel")
        for method, url, *_ in transport.calls
    )
    assert transport.calls[-1][1].endswith("/sdcpp/v1/jobs/job-1")


def test_load_model_uses_registered_model_name_without_saving_options():
    transport = FakeTransport(body={"status": "success", "model_name": "SD-Turbo"})

    result = make_client(transport).load_model("SD-Turbo")

    assert result["status"] == "success"
    method, url, payload, *_ = transport.calls[0]
    assert (method, url, payload) == (
        "POST", "http://127.0.0.1:13305/v1/load", {"model_name": "SD-Turbo"}
    )


def test_generate_image_async_refuses_backend_without_generation_cancellation():
    responses = _native_generation_responses()
    responses[3] = (200, {
        "supported_modes": ["img_gen"],
        "features_by_mode": {"img_gen": {"cancel_generating": False}},
    })
    transport = SequenceTransport(responses)

    with pytest.raises(LemonadeProtocolError, match="does not advertise cancellable"):
        make_client(transport).generate_image_async(
            "SD-Turbo", "zamek na wzgórzu", cancellation=RequestCancellation()
        )

    assert not any(url.endswith("/sdcpp/v1/img_gen") for _, url, *_ in transport.calls)


def test_generate_image_async_reuses_an_already_loaded_model_without_reloading_it():
    transport = SequenceTransport([
        (200, {"all_models_loaded": [{
            "model_name": "SD-Turbo", "recipe": "sd-cpp",
            "backend_url": "http://127.0.0.1:8002/v1",
        }]}),
        (200, {"supported_modes": ["img_gen"], "features_by_mode": {
            "img_gen": {"cancel_generating": True},
        }}),
        (202, {"id": "job-1", "status": "queued"}),
        (200, {"id": "job-1", "status": "completed", "result": {
            "images": [{"b64_json": "cG5n"}],
        }}),
    ])

    result = make_client(transport).generate_image_async(
        "SD-Turbo", "zamek na wzgórzu", cancellation=RequestCancellation()
    )

    assert result["data"][0]["b64_json"] == "cG5n"
    assert transport.calls[1][1] == "http://127.0.0.1:8002/sdcpp/v1/capabilities"
    assert not any(url.endswith("/v1/load") for _, url, *_ in transport.calls)
