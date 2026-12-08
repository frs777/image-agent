from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

PROTOCOL_VERSION = 1
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class DelegationProtocolError(ValueError):
    """Raised when the CLI response violates the delegation protocol."""


@dataclass(frozen=True, slots=True)
class DelegationResponse:
    status: str
    request_id: str | None
    exit_code: int
    result: Mapping[str, Any] | None = None
    error: Mapping[str, Any] | None = None


def validate_request_id(value: str | None) -> str | None:
    """Validate a short, shell-safe correlation identifier."""
    if value is None:
        return None
    if not isinstance(value, str) or not _REQUEST_ID_PATTERN.fullmatch(value):
        raise ValueError(
            "request_id must be 1-128 characters: letters, digits, dot, underscore, colon or hyphen"
        )
    return value


def build_success_payload(result: Any, request_id: str | None = None) -> dict[str, Any]:
    request_id = validate_request_id(request_id)
    payload = result.to_dict() if hasattr(result, "to_dict") else dict(result)
    payload["protocol_version"] = PROTOCOL_VERSION
    payload["request_id"] = request_id
    return payload


def build_error_payload(exc: Exception, request_id: str | None = None) -> dict[str, Any]:
    request_id = validate_request_id(request_id)
    error_type = type(exc).__name__
    code = re.sub(r"(?<!^)(?=[A-Z])", "_", error_type).upper()
    message = str(exc)
    return {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request_id,
        "status": "error",
        # Keep the original fields for consumers of the pre-protocol CLI.
        "error": message,
        "error_type": error_type,
        "error_info": {
            "code": code,
            "type": error_type,
            "message": message,
            # Retrying image generation can create duplicate outputs; never
            # advertise automatic retry as safe.
            "retryable": False,
        },
    }


def parse_cli_response(
    *,
    stdout: str,
    stderr: str,
    exit_code: int,
    expected_request_id: str | None = None,
) -> DelegationResponse:
    """Parse and validate the machine-readable CLI response and exit status."""
    expected_request_id = validate_request_id(expected_request_id)
    if exit_code in (0, 3):
        raw_payload = stdout
    elif exit_code == 2:
        raw_payload = stderr
    else:
        raise DelegationProtocolError(f"unsupported CLI exit code: {exit_code}")

    try:
        payload = json.loads(raw_payload)
    except (TypeError, json.JSONDecodeError) as exc:
        raise DelegationProtocolError("CLI did not return one valid JSON object") from exc

    if not isinstance(payload, dict):
        raise DelegationProtocolError("CLI JSON response must be an object")
    if type(payload.get("protocol_version")) is not int or payload["protocol_version"] != PROTOCOL_VERSION:
        raise DelegationProtocolError("unsupported or missing protocol_version")

    request_id = payload.get("request_id")
    if request_id is not None:
        try:
            request_id = validate_request_id(request_id)
        except ValueError as exc:
            raise DelegationProtocolError("invalid response request_id") from exc
    if expected_request_id is not None and request_id != expected_request_id:
        raise DelegationProtocolError("response request_id does not match the request")

    status = payload.get("status")
    if status == "error":
        if exit_code != 2:
            raise DelegationProtocolError("error response requires exit code 2")
        error = payload.get("error_info")
        if not isinstance(error, dict):
            raise DelegationProtocolError("error response is missing error_info")
        required_error_fields = ("code", "type", "message", "retryable")
        if any(field not in error for field in required_error_fields):
            raise DelegationProtocolError("error_info is missing required fields")
        if not all(isinstance(error[field], str) for field in required_error_fields[:3]):
            raise DelegationProtocolError("error_info text fields must be strings")
        if not isinstance(error["retryable"], bool):
            raise DelegationProtocolError("error_info.retryable must be boolean")
        return DelegationResponse(
            status="error",
            request_id=request_id,
            exit_code=exit_code,
            error=error,
        )

    required_result_fields = (
        "operation",
        "status",
        "adapter_id",
        "model_id",
        "output_path",
        "details",
        "missing_fields",
        "available_models",
    )
    if any(field not in payload for field in required_result_fields):
        raise DelegationProtocolError("success response is missing required result fields")
    if not isinstance(payload["operation"], str) or not isinstance(payload["status"], str):
        raise DelegationProtocolError("operation and status must be strings")
    if not isinstance(payload["adapter_id"], str):
        raise DelegationProtocolError("adapter_id must be a string")
    if payload["model_id"] is not None and not isinstance(payload["model_id"], str):
        raise DelegationProtocolError("model_id must be a string or null")
    if payload["output_path"] is not None and not isinstance(payload["output_path"], str):
        raise DelegationProtocolError("output_path must be a string or null")
    if not isinstance(payload["details"], dict):
        raise DelegationProtocolError("details must be an object")
    for field in ("missing_fields", "available_models"):
        if not isinstance(payload[field], list) or not all(
            isinstance(item, str) for item in payload[field]
        ):
            raise DelegationProtocolError(f"{field} must be an array of strings")

    if status in ("completed", "dry_run") and exit_code != 0:
        raise DelegationProtocolError(f"{status} response requires exit code 0")
    if status == "needs_selection" and exit_code != 3:
        raise DelegationProtocolError("needs_selection response requires exit code 3")
    if status not in ("completed", "dry_run", "needs_selection"):
        raise DelegationProtocolError(f"unsupported result status: {status!r}")

    return DelegationResponse(
        status=status,
        request_id=request_id,
        exit_code=exit_code,
        result=payload,
    )
