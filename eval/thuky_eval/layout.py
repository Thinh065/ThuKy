"""Bố cục in dùng chung cho bản PDF và bản ảnh (dòng chữ, bảng, khoảng trống)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Style = Literal["title", "center", "center_bold", "heading", "body", "right", "right_bold", "small"]
Align = Literal["L", "C", "R"]


@dataclass(frozen=True)
class Line:
    text: str
    style: Style = "body"


@dataclass(frozen=True)
class Table:
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    widths: tuple[float, ...]  # tỉ lệ, cộng lại bằng 1
    aligns: tuple[Align, ...]


@dataclass(frozen=True)
class Spacer:
    lines: float = 0.6


Block = Line | Table | Spacer


def money(n: int) -> str:
    """1250000 → "1.250.000" (dấu chấm ngăn cách hàng nghìn, kiểu Việt Nam)."""
    return f"{n:,}".replace(",", ".")
