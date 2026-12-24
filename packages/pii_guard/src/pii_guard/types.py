"""Kiểu dữ liệu và kho ánh xạ (Vault) cho PII Guard."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

PiiKind = Literal["TEN", "CCCD", "SDT", "MST", "STK", "EMAIL", "DIACHI"]

_WS = re.compile(r"\s+")


def canonicalize(kind: PiiKind, value: str) -> str:
    """Chuẩn hóa khóa so khớp lặp lại trong cùng một tài liệu."""
    text = unicodedata.normalize("NFC", value).strip()
    text = _WS.sub(" ", text)
    if kind == "SDT":
        digits = "".join(c for c in text if c.isdigit())
        if digits.startswith("84") and len(digits) in (10, 11):
            digits = "0" + digits[2:]
        return digits
    if kind in ("CCCD", "MST", "STK"):
        return text.replace(" ", "")
    return text.casefold()


@dataclass(frozen=True)
class PiiMatch:
    """Một đoạn PII được phát hiện trong văn bản gốc (sau NFC)."""

    kind: PiiKind
    value: str
    start: int
    end: int
    token: str = ""


@dataclass
class PiiVault:
    """Kho ánh xạ cục bộ `[KIND_N]` ↔ giá trị PII thật (không gửi ra Cloud LLM)."""

    token_to_value: dict[str, str] = field(default_factory=dict)
    token_to_kind: dict[str, PiiKind] = field(default_factory=dict)
    _key_to_token: dict[tuple[PiiKind, str], str] = field(default_factory=dict)
    _counters: dict[PiiKind, int] = field(default_factory=dict)

    def register(self, kind: PiiKind, value: str) -> str:
        """Cấp token nhất quán `[KIND_N]` cho giá trị PII; giá trị trùng nhận lại đúng token cũ."""
        clean = _WS.sub(" ", unicodedata.normalize("NFC", value).strip())
        key = (kind, canonicalize(kind, clean))
        existing = self._key_to_token.get(key)
        if existing is not None:
            return existing
        index = self._counters.get(kind, 0) + 1
        self._counters[kind] = index
        token = f"[{kind}_{index}]"
        self._key_to_token[key] = token
        self.token_to_value[token] = clean
        self.token_to_kind[token] = kind
        return token

    def lookup(self, token: str) -> str | None:
        return self.token_to_value.get(token)

    def __len__(self) -> int:
        return len(self.token_to_value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "entries": [
                {"token": token, "kind": self.token_to_kind[token], "value": value}
                for token, value in self.token_to_value.items()
            ]
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PiiVault:
        vault = cls()
        for entry in data.get("entries", []):
            kind: PiiKind = entry["kind"]
            value: str = entry["value"]
            token: str = entry["token"]
            clean = _WS.sub(" ", unicodedata.normalize("NFC", value).strip())
            vault.token_to_value[token] = clean
            vault.token_to_kind[token] = kind
            vault._key_to_token[(kind, canonicalize(kind, clean))] = token
            suffix = token.strip("[]").rsplit("_", 1)[-1]
            if suffix.isdigit():
                vault._counters[kind] = max(vault._counters.get(kind, 0), int(suffix))
        return vault


@dataclass(frozen=True)
class MaskResult:
    """Kết quả sau khi che PII khỏi văn bản."""

    masked_text: str
    vault: PiiVault
    matches: tuple[PiiMatch, ...]

    def leaked(self, expected_values: Iterable[str]) -> list[str]:
        """Trả về danh sách giá trị PII thật vẫn còn sót nguyên văn trong `masked_text`."""
        collapsed = _WS.sub(" ", unicodedata.normalize("NFC", self.masked_text))
        missing: list[str] = []
        for raw in expected_values:
            needle = _WS.sub(" ", unicodedata.normalize("NFC", raw).strip())
            if needle and needle in collapsed:
                missing.append(raw)
        return missing
