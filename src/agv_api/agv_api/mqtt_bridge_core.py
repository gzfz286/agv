from __future__ import annotations

from typing import Any

from .http_server import ApiContext, dispatch
from .standard_protocol import (
    COMMAND_API_FORWARD,
    StandardProtocolError,
    build_ack_payload,
    parse_command_payload,
)


def handle_standard_command(
    payload: str | bytes | dict[str, Any],
    ctx: ApiContext,
    *,
    expected_vehicle_id: str | None = None,
    now: str | None = None,
) -> dict[str, Any]:
    try:
        command = parse_command_payload(payload)
        if expected_vehicle_id is not None and command.vehicle_id != expected_vehicle_id:
            return build_ack_payload(
                vehicle_id=expected_vehicle_id,
                request_id=command.request_id,
                ok=False,
                error_code="VEHICLE_NOT_FOUND",
                error_msg="vehicle not found",
                now=now,
            )
        if command.command != COMMAND_API_FORWARD:
            return build_ack_payload(
                vehicle_id=command.vehicle_id,
                request_id=command.request_id,
                ok=False,
                error_code="UNSUPPORTED_COMMAND",
                error_msg="unsupported command",
                now=now,
            )
        return _handle_api_forward(command.vehicle_id, command.request_id, command.data, ctx, now=now)
    except StandardProtocolError as exc:
        return build_ack_payload(
            vehicle_id=expected_vehicle_id or getattr(ctx, "vehicle_id", ""),
            request_id="",
            ok=False,
            error_code="INVALID_PARAM",
            error_msg=str(exc),
            now=now,
        )


def _handle_api_forward(
    vehicle_id: str,
    request_id: str,
    data: dict[str, Any],
    ctx: ApiContext,
    *,
    now: str | None,
) -> dict[str, Any]:
    method = str(data.get("method", "GET")).upper()
    path = str(data.get("path", ""))
    body = data.get("body")
    if method == "POST" and body is None:
        body = {}
    if method == "POST" and not isinstance(body, dict):
        return build_ack_payload(
            vehicle_id=vehicle_id,
            request_id=request_id,
            ok=False,
            error_code="INVALID_PARAM",
            error_msg="body must be an object",
            now=now,
        )

    status, response = dispatch(method, path, {}, body if isinstance(body, dict) else None, ctx)
    ok = 200 <= int(status) < 400 and bool(response.get("ok", False))
    if ok:
        return build_ack_payload(
            vehicle_id=vehicle_id,
            request_id=request_id,
            ok=True,
            data={"status": status, "payload": response},
            now=now,
        )
    return build_ack_payload(
        vehicle_id=vehicle_id,
        request_id=request_id,
        ok=False,
        error_code=str(response.get("errorCode", "SYS_ERROR")),
        error_msg=str(response.get("errorMsg", "request failed")),
        data={"status": status, "payload": response},
        now=now,
    )
