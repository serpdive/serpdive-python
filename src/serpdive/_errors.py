"""Typed errors mapped from the API's stable error codes.

Every non-200 response carries `{"error": <stable code>, "message": <human,
actionable sentence>}`. The `code` decides the exception class; the message
is surfaced verbatim so the fix is always in the traceback.
"""

from __future__ import annotations

from typing import Optional


class SerpDiveError(Exception):
    """Base class for every SERPdive API error."""

    def __init__(self, message: str, *, code: Optional[str] = None, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code

    def __str__(self) -> str:
        if self.code:
            return f"[{self.code}] {self.message}"
        return self.message


class AuthenticationError(SerpDiveError):
    """Missing, invalid, or revoked API key (`missing_api_key`, `invalid_api_key`)."""


class InvalidRequestError(SerpDiveError):
    """The request itself is malformed (`invalid_json`, `missing_query`)."""


class RateLimitError(SerpDiveError):
    """Too many requests per second/minute (`rate_limit_exceeded`). Slow down and retry."""


class QuotaExceededError(SerpDiveError):
    """Monthly credits exhausted (`monthly_quota_exceeded`). Upgrade or wait for renewal."""


class ServerError(SerpDiveError):
    """Transient service failure (`server_busy`, `search_failed`). Never billed; safe to retry."""


_CODE_TO_ERROR = {
    "missing_api_key": AuthenticationError,
    "invalid_api_key": AuthenticationError,
    "invalid_json": InvalidRequestError,
    "missing_query": InvalidRequestError,
    "rate_limit_exceeded": RateLimitError,
    "monthly_quota_exceeded": QuotaExceededError,
    "server_busy": ServerError,
    "search_failed": ServerError,
}


def error_from_response(status_code: int, payload: object) -> SerpDiveError:
    """Build the right exception from a non-200 response body."""
    code = None
    message = f"Unexpected API response (HTTP {status_code})."
    if isinstance(payload, dict):
        raw_code = payload.get("error")
        code = raw_code if isinstance(raw_code, str) else None
        raw_message = payload.get("message")
        if isinstance(raw_message, str) and raw_message:
            message = raw_message
    cls = _CODE_TO_ERROR.get(code or "")
    if cls is None:
        if status_code == 401:
            cls = AuthenticationError
        elif status_code == 400:
            cls = InvalidRequestError
        elif status_code == 429:
            cls = RateLimitError
        elif status_code >= 500:
            cls = ServerError
        else:
            cls = SerpDiveError
    return cls(message, code=code, status_code=status_code)
