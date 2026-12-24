"""Che PII thành token `[KIND_N]` và mở lại giá trị thật từ PiiVault cục bộ."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from pii_guard.detector import detect_pii
from pii_guard.types import MaskResult, PiiMatch, PiiVault

_TOKEN_RE = re.compile(r"\[(?:TEN|CCCD|SDT|MST|STK|EMAIL|DIACHI)_\d+\]")


def mask_text(text: str, vault: PiiVault | None = None) -> MaskResult:
    """Phát hiện và thay thế toàn bộ PII trong `text` bằng token `[KIND_N]`."""
    nfc = unicodedata.normalize("NFC", text)
    active_vault = vault if vault is not None else PiiVault()
    raw_matches = detect_pii(nfc)

    parts: list[str] = []
    assigned: list[PiiMatch] = []
    cursor = 0
    for match in raw_matches:
        token = active_vault.register(match.kind, match.value)
        parts.append(nfc[cursor : match.start])
        parts.append(token)
        cursor = match.end
        assigned.append(
            PiiMatch(
                kind=match.kind,
                value=match.value,
                start=match.start,
                end=match.end,
                token=token,
            )
        )
    parts.append(nfc[cursor:])
    return MaskResult(masked_text="".join(parts), vault=active_vault, matches=tuple(assigned))


def unmask_text(text: str, vault: PiiVault) -> str:
    """Khôi phục mọi token `[KIND_N]` trong chuỗi về giá trị thật từ `vault`."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        restored = vault.lookup(token)
        return restored if restored is not None else token

    return _TOKEN_RE.sub(_replace, text)


def unmask_data(obj: Any, vault: PiiVault) -> Any:
    """Khôi phục đệ quy mọi token `[KIND_N]` trong JSON trích xuất (gồm cả `source_quote`)."""
    if isinstance(obj, str):
        return unmask_text(obj, vault)
    if isinstance(obj, list):
        return [unmask_data(item, vault) for item in obj]
    if isinstance(obj, dict):
        return {key: unmask_data(value, vault) for key, value in obj.items()}
    return obj
