"""Gửi sự kiện duyệt hồ sơ (CHỈ chứa `masked_fields`, 0 byte PII thật) sang webhook n8n."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx


@dataclass(frozen=True)
class WebhookOutcome:
    sent: bool
    status_code: int | None
    detail: str


def send_approval_webhook(
    url: str,
    secret: str,
    payload: dict[str, Any],
    timeout: float = 8.0,
) -> WebhookOutcome:
    """Bắn POST JSON sang n8n khi hồ sơ được duyệt; tự ký `X-Thuky-Signature` nếu có secret."""
    if not url:
        return WebhookOutcome(sent=False, status_code=None, detail="disabled")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return WebhookOutcome(sent=False, status_code=None, detail="invalid_webhook_url")
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if secret:
        sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-Thuky-Signature"] = f"sha256={sig}"
    try:
        resp = httpx.post(
            url,
            content=body,
            headers=headers,
            timeout=timeout,
            follow_redirects=False,
        )
        ok = 200 <= resp.status_code < 300
        return WebhookOutcome(
            sent=ok,
            status_code=resp.status_code,
            detail="ok" if ok else f"HTTP {resp.status_code}",
        )
    except Exception as exc:
        return WebhookOutcome(sent=False, status_code=None, detail=str(exc))
