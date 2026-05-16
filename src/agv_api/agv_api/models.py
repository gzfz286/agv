from __future__ import annotations

from datetime import datetime, timezone


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def ok_response(data: dict, message: str = "查询成功", *, now: str | None = None) -> dict:
    return {
        "ok": True,
        "data": data,
        "message": message,
        "timestamp": now or utc_now(),
    }


def error_response(error_code: str, error_msg: str, *, now: str | None = None) -> dict:
    return {
        "ok": False,
        "errorCode": error_code,
        "errorMsg": error_msg,
        "timestamp": now or utc_now(),
    }


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
