from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from .delegation import (
    PROTOCOL_VERSION,
    DelegationProtocolError,
    parse_cli_response,
    validate_request_id,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="image-agent-delegator",
        description="Validated request/response wrapper for the local image-agent CLI.",
    )
    parser.add_argument("--request-id", required=True, type=validate_request_id)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Execute the operation. Without this flag the wrapper performs a dry run.",
    )
    parser.add_argument("--model")
    parser.add_argument("--llm")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--steps", type=int)
    parser.add_argument("--cfg-scale", type=float)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output")
    parser.add_argument("--temporary-output", action="store_true")
    parser.add_argument("--lang", choices=("PL", "EN"))
    parser.add_argument("request")
    return parser


def _emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _protocol_error(request_id: str, message: str, *, cli_exit_code: int | None = None) -> dict:
    error = {
        "code": "INVALID_CLI_RESPONSE",
        "type": "DelegationProtocolError",
        "message": message,
        "retryable": False,
    }
    if cli_exit_code is not None:
        error["cli_exit_code"] = cli_exit_code
    return {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request_id,
        "status": "protocol_error",
        "exit_code": 70,
        "result": None,
        "error": error,
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    runner: Callable = subprocess.run,
) -> int:
    args = build_parser().parse_args(argv)
    request_id = validate_request_id(args.request_id)
    command = [
        sys.executable,
        "-m",
        "image_agent",
        "--json",
        "--request-id",
        request_id,
    ]
    if not args.execute:
        command.append("--dry-run")

    forwarded = (
        ("--model", args.model),
        ("--llm", args.llm),
        ("--width", args.width),
        ("--height", args.height),
        ("--steps", args.steps),
        ("--cfg-scale", args.cfg_scale),
        ("--seed", args.seed),
        ("--output", args.output),
        ("--lang", args.lang),
    )
    for option, value in forwarded:
        if value is not None:
            command.extend((option, str(value)))
    if args.temporary_output:
        command.append("--temporary-output")
    # Keep arbitrary user text positional, even if it begins with a dash.
    command.extend(("--", args.request))

    environment = os.environ.copy()
    project_source = str(PROJECT_ROOT / "src")
    existing_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        os.pathsep.join((project_source, existing_pythonpath))
        if existing_pythonpath
        else project_source
    )
    try:
        completed = runner(
            command,
            cwd=str(PROJECT_ROOT),
            env=environment,
            capture_output=True,
            text=True,
            shell=False,
            check=False,
        )
    except OSError as exc:
        _emit({
            "protocol_version": PROTOCOL_VERSION,
            "request_id": request_id,
            "status": "error",
            "exit_code": 70,
            "result": None,
            "error": {
                "code": "CLI_LAUNCH_FAILED",
                "type": type(exc).__name__,
                "message": str(exc),
                "retryable": False,
            },
        })
        return 70

    try:
        response = parse_cli_response(
            stdout=completed.stdout,
            stderr=completed.stderr,
            exit_code=completed.returncode,
            expected_request_id=request_id,
        )
    except DelegationProtocolError as exc:
        _emit(_protocol_error(
            request_id,
            str(exc),
            cli_exit_code=completed.returncode,
        ))
        return 70

    _emit({
        "protocol_version": PROTOCOL_VERSION,
        "request_id": response.request_id,
        "status": response.status,
        "exit_code": response.exit_code,
        "result": response.result,
        "error": response.error,
    })
    return response.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
