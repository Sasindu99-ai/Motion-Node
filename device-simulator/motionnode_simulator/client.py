"""HTTP client and injectable transport for Motion-Node-API device endpoints."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Literal, Protocol

UploadOutcome = Literal["acked", "retry", "reject", "auth_error"]


@dataclass(frozen=True)
class ApiResult:
    status_code: int | None
    body: dict[str, Any] | None = None
    error: str | None = None
    is_network_error: bool = False


class Transport(Protocol):
    def request(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        json_body: dict[str, Any] | None,
        timeout_s: float,
    ) -> ApiResult: ...


class UrllibTransport:
    """Stdlib HTTP transport that never logs authorization headers."""

    def request(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        json_body: dict[str, Any] | None,
        timeout_s: float,
    ) -> ApiResult:
        data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        req = urllib.request.Request(url=url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw) if raw else None
                body = parsed if isinstance(parsed, dict) else None
                return ApiResult(status_code=int(resp.status), body=body)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw) if raw else None
                body = parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                body = None
            error_msg = raw[:300] if raw else f"HTTP {exc.code}"
            return ApiResult(status_code=int(exc.code), body=body, error=error_msg)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return ApiResult(status_code=None, error=str(exc)[:300], is_network_error=True)


def classify_upload_result(result: ApiResult, expected_batch_id: str) -> UploadOutcome:
    """Classify a telemetry batch upload response per contract retry rules."""
    if result.is_network_error or result.status_code is None:
        return "retry"
    if result.status_code in (200, 201):
        ack_batch_id = result.body.get("batch_id") if isinstance(result.body, dict) else None
        if str(ack_batch_id) == expected_batch_id:
            return "acked"
        return "retry"
    if result.status_code in (401, 403):
        return "auth_error"
    if result.status_code in (400, 409, 413):
        return "reject"
    if result.status_code == 429 or result.status_code >= 500:
        return "retry"
    return "reject"


class DeviceApiClient:
    """Device-authenticated API client for /api/device/v1/* endpoints."""

    def __init__(
        self,
        *,
        base_url: str,
        device_token: str,
        transport: Transport | None = None,
        timeout_s: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._device_token = device_token
        self._transport: Transport = transport if transport is not None else UrllibTransport()
        self._timeout_s = timeout_s

    def _headers(self, *, has_body: bool) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Authorization": f"Device {self._device_token}",
        }
        if has_body:
            headers["Content-Type"] = "application/json"
        return headers

    def get_config(self) -> ApiResult:
        return self._transport.request(
            method="GET",
            url=f"{self._base_url}/api/device/v1/config/",
            headers=self._headers(has_body=False),
            json_body=None,
            timeout_s=self._timeout_s,
        )

    def send_heartbeat(self, payload: dict[str, Any]) -> ApiResult:
        return self._transport.request(
            method="POST",
            url=f"{self._base_url}/api/device/v1/heartbeat/",
            headers=self._headers(has_body=True),
            json_body=payload,
            timeout_s=self._timeout_s,
        )

    def start_session(self, payload: dict[str, Any]) -> ApiResult:
        return self._transport.request(
            method="POST",
            url=f"{self._base_url}/api/device/v1/sessions/",
            headers=self._headers(has_body=True),
            json_body=payload,
            timeout_s=self._timeout_s,
        )

    def stop_session(self, session_id: str, payload: dict[str, Any]) -> ApiResult:
        return self._transport.request(
            method="POST",
            url=f"{self._base_url}/api/device/v1/sessions/{session_id}/stop/",
            headers=self._headers(has_body=True),
            json_body=payload,
            timeout_s=self._timeout_s,
        )

    def upload_batch(self, payload: dict[str, Any]) -> ApiResult:
        return self._transport.request(
            method="POST",
            url=f"{self._base_url}/api/device/v1/telemetry/batches/",
            headers=self._headers(has_body=True),
            json_body=payload,
            timeout_s=self._timeout_s,
        )
