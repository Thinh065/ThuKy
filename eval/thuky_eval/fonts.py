"""Tìm font TTF có đủ dấu tiếng Việt (Arial trên Windows/macOS, DejaVu trên Linux CI)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_CANDIDATES = (
    (Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")),
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ),
    (
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ),
)


@dataclass(frozen=True)
class FontSet:
    regular: Path
    bold: Path


def find_fonts() -> FontSet:
    """Ưu tiên biến môi trường THUKY_FONT_REGULAR / THUKY_FONT_BOLD, sau đó đường dẫn mặc định."""
    env_regular, env_bold = os.environ.get("THUKY_FONT_REGULAR"), os.environ.get("THUKY_FONT_BOLD")
    if env_regular and env_bold:
        return FontSet(Path(env_regular), Path(env_bold))
    for regular, bold in _CANDIDATES:
        if regular.exists() and bold.exists():
            return FontSet(regular, bold)
    raise FileNotFoundError(
        "Không tìm thấy font có dấu tiếng Việt. Trên Ubuntu: "
        "sudo apt-get install fonts-dejavu-core; "
        "hoặc đặt THUKY_FONT_REGULAR và THUKY_FONT_BOLD trỏ tới file .ttf."
    )
