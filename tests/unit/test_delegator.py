import json
from subprocess import CompletedProcess

from image_agent.application import ImageTaskResult
from image_agent.delegation import build_error_payload, build_success_payload
from image_agent.delegator import main


def result_payload(status="dry_run", request_id="task-123"):
    result = ImageTaskResult(
        operation="inspect",
        status=status,
        adapter_id="local.inspect",
        model_id=None,
        output_path="/tmp/example.png",
        details={"width": 20, "height": 10, "format": "PNG"},
        missing_fields=[],
        available_models=[],
    )
    return build_success_payload(result, request_id)


def test_delegator_defaults_to_dry_run_and_returns_normalized_result(monkeypatch, capsys):
    monkeypatch.setenv("PYTHONPATH", "/existing/python/path")
    calls = []

    def runner(command, **kwargs):
        calls.append((command, kwargs))
        return CompletedProcess(
            command,
            0,
            stdout=json.dumps(result_payload()),
            stderr="",
        )

    exit_code = main(
        ["--request-id", "task-123", "Sprawdź obraz /tmp/example.png"],
        runner=runner,
    )

    payload = json.loads(capsys.readouterr().out)
    command, kwargs = calls[0]
    assert exit_code == 0
    assert payload["status"] == "dry_run"
    assert payload["request_id"] == "task-123"
    assert payload["result"]["operation"] == "inspect"
    assert "--dry-run" in command
    assert "--json" in command
    assert command[-2:] == ["--", "Sprawdź obraz /tmp/example.png"]
    assert kwargs["shell"] is False
    assert kwargs["env"]["PYTHONPATH"].endswith(":/existing/python/path")
    assert kwargs["cwd"].endswith("/image-agent")


def test_delegator_executes_only_when_execute_flag_is_explicit(capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return CompletedProcess(
            command,
            0,
            stdout=json.dumps(result_payload("completed")),
            stderr="",
        )

    exit_code = main(
        ["--request-id", "task-123", "--execute", "Sprawdź obraz /tmp/example.png"],
        runner=runner,
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["status"] == "completed"
    assert "--dry-run" not in calls[0]


def test_delegator_normalizes_cli_error(capsys):
    def runner(command, **kwargs):
        return CompletedProcess(
            command,
            2,
            stdout="",
            stderr=json.dumps(build_error_payload(ValueError("bad input"), "task-123")),
        )

    exit_code = main(
        ["--request-id", "task-123", "Sprawdź obraz /tmp/example.png"],
        runner=runner,
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 2
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "VALUE_ERROR"


def test_delegator_forwards_automatic_temporary_output_without_output_path(capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return CompletedProcess(
            command,
            0,
            stdout=json.dumps(result_payload("dry_run")),
            stderr="",
        )

    exit_code = main(
        [
            "--request-id", "task-123",
            "--temporary-output",
            "Wygeneruj obraz",
        ],
        runner=runner,
    )

    assert exit_code == 0
    assert "--temporary-output" in calls[0]
    assert "--request-id" in calls[0]
    assert "--output" not in calls[0]
    assert "--dry-run" in calls[0]


def test_delegator_reports_protocol_mismatch_without_retrying(capsys):
    def runner(command, **kwargs):
        return CompletedProcess(
            command,
            0,
            stdout=json.dumps(result_payload(request_id="other-task")),
            stderr="",
        )

    exit_code = main(
        ["--request-id", "task-123", "Sprawdź obraz /tmp/example.png"],
        runner=runner,
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 70
    assert payload["status"] == "protocol_error"
    assert payload["error"]["retryable"] is False


def test_delegator_forwards_temporary_output_mode(capsys):
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        return CompletedProcess(
            command,
            0,
            stdout=json.dumps(result_payload("completed")),
            stderr="",
        )

    exit_code = main(
        [
            "--request-id", "task-123",
            "--execute",
            "--temporary-output",
            "--output", "/tmp/image-agent-task/intermediate.png",
            "Wygeneruj obraz",
        ],
        runner=runner,
    )

    assert exit_code == 0
    assert "--temporary-output" in calls[0]
    assert calls[0][calls[0].index("--output") + 1] == "/tmp/image-agent-task/intermediate.png"
