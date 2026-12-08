import json

import pytest

from image_agent.application import ImageTaskResult
from image_agent.delegation import (
    DelegationProtocolError,
    build_error_payload,
    build_success_payload,
    parse_cli_response,
    validate_request_id,
)


def sample_result(status="completed"):
    return ImageTaskResult(
        operation="inspect",
        status=status,
        adapter_id="local.inspect",
        model_id=None,
        output_path="/tmp/example.png",
        details={"width": 20, "height": 10, "format": "PNG"},
        missing_fields=[],
        available_models=[],
    )


def test_success_payload_preserves_result_and_adds_protocol_correlation():
    payload = build_success_payload(sample_result(), "task-123")

    assert payload["protocol_version"] == 1
    assert payload["request_id"] == "task-123"
    assert payload["operation"] == "inspect"
    assert payload["status"] == "completed"
    assert payload["details"]["width"] == 20


def test_error_payload_has_stable_error_envelope_and_legacy_fields():
    payload = build_error_payload(ValueError("bad input"), "task-123")

    assert payload["protocol_version"] == 1
    assert payload["request_id"] == "task-123"
    assert payload["status"] == "error"
    assert payload["error"] == "bad input"
    assert payload["error_type"] == "ValueError"
    assert payload["error_info"] == {
        "code": "VALUE_ERROR",
        "type": "ValueError",
        "message": "bad input",
        "retryable": False,
    }


def test_parser_accepts_completed_response_with_matching_request_id():
    payload = build_success_payload(sample_result(), "task-123")
    response = parse_cli_response(
        stdout=json.dumps(payload),
        stderr="",
        exit_code=0,
        expected_request_id="task-123",
    )

    assert response.status == "completed"
    assert response.request_id == "task-123"
    assert response.result["operation"] == "inspect"
    assert response.error is None


def test_parser_accepts_needs_selection_only_with_exit_code_three():
    payload = build_success_payload(sample_result("needs_selection"), "task-123")
    response = parse_cli_response(
        stdout=json.dumps(payload),
        stderr="",
        exit_code=3,
        expected_request_id="task-123",
    )

    assert response.status == "needs_selection"
    assert response.exit_code == 3


def test_parser_rejects_mismatched_request_id():
    payload = build_success_payload(sample_result(), "different-id")

    with pytest.raises(DelegationProtocolError, match="request_id"):
        parse_cli_response(
            stdout=json.dumps(payload),
            stderr="",
            exit_code=0,
            expected_request_id="task-123",
        )


def test_parser_rejects_success_status_with_wrong_exit_code():
    payload = build_success_payload(sample_result(), "task-123")

    with pytest.raises(DelegationProtocolError, match="exit code"):
        parse_cli_response(
            stdout=json.dumps(payload),
            stderr="",
            exit_code=3,
            expected_request_id="task-123",
        )


def test_parser_reads_structured_errors_from_stderr():
    payload = build_error_payload(RuntimeError("runtime unavailable"), "task-123")
    response = parse_cli_response(
        stdout="",
        stderr=json.dumps(payload),
        exit_code=2,
        expected_request_id="task-123",
    )

    assert response.status == "error"
    assert response.error["code"] == "RUNTIME_ERROR"
    assert response.error["retryable"] is False


@pytest.mark.parametrize("value", ["", "has space", "bad/id", "x" * 129, "line\nbreak"])
def test_request_id_rejects_empty_or_unsafe_values(value):
    with pytest.raises(ValueError):
        validate_request_id(value)


def test_request_id_accepts_uuid_like_value():
    assert validate_request_id("9c7e1d2a-0b3f-4d5e-8f90-a123456789ab") == (
        "9c7e1d2a-0b3f-4d5e-8f90-a123456789ab"
    )



def test_cli_json_success_echoes_request_id(monkeypatch, capsys):
    from image_agent.cli import main

    class FakeApplication:
        def run(self, request, dry_run=False, *, overrides=None):
            return sample_result("dry_run" if dry_run else "completed")

    monkeypatch.setattr("image_agent.cli.ImageApplication", FakeApplication)

    exit_code = main(["Sprawdź obraz /tmp/example.png", "--json", "--request-id", "task-123"])

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["protocol_version"] == 1
    assert payload["request_id"] == "task-123"
    assert payload["status"] == "completed"


def test_cli_json_error_uses_versioned_error_envelope(monkeypatch, capsys):
    from image_agent.cli import main

    class FailingApplication:
        def run(self, request, dry_run=False, *, overrides=None):
            raise ValueError("invalid image request")

    monkeypatch.setattr("image_agent.cli.ImageApplication", FailingApplication)

    exit_code = main(["Sprawdź obraz /tmp/example.png", "--json", "--request-id", "task-123"])

    payload = json.loads(capsys.readouterr().err)
    assert exit_code == 2
    assert payload["protocol_version"] == 1
    assert payload["request_id"] == "task-123"
    assert payload["status"] == "error"
    assert payload["error_info"]["code"] == "VALUE_ERROR"


def test_cli_rejects_request_id_without_json(capsys):
    from image_agent.cli import main

    with pytest.raises(SystemExit) as caught:
        main(["Sprawdź obraz /tmp/example.png", "--request-id", "task-123"])

    assert caught.value.code == 2
    assert "--request-id requires --json" in capsys.readouterr().err


def test_cli_accepts_prompt_after_option_terminator(monkeypatch, capsys):
    from image_agent.cli import main

    class FakeApplication:
        def run(self, request, dry_run=False, *, overrides=None):
            assert request == "--this-is-user-text"
            return sample_result("dry_run" if dry_run else "completed")

    monkeypatch.setattr("image_agent.cli.ImageApplication", FakeApplication)

    exit_code = main([
        "--json", "--request-id", "task-123", "--dry-run", "--", "--this-is-user-text"
    ])

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["request_id"] == "task-123"
    assert payload["status"] == "dry_run"
