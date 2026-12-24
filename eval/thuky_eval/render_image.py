"""Vẽ bố cục thành ảnh "chụp/scan" có nghiêng, mờ, nhiễu bằng Pillow (để thử OCR local).

Nhiễu lấy từ `random.Random` có seed nên cùng seed luôn ra cùng ảnh.
"""

from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from thuky_eval.fonts import FontSet
from thuky_eval.layout import Block, Line, Spacer, Table

PAGE_W, PAGE_H = 1240, 1754  # A4 ở 150 dpi
MARGIN = 90
# style → (cỡ chữ px, đậm, căn lề)
_STYLES: dict[str, tuple[int, bool, str]] = {
    "title": (31, True, "C"),
    "center": (23, False, "C"),
    "center_bold": (23, True, "C"),
    "heading": (22, True, "L"),
    "body": (22, False, "L"),
    "right": (22, False, "R"),
    "right_bold": (23, True, "R"),
    "small": (19, False, "C"),
}


class _Pager:
    def __init__(self, fonts: FontSet) -> None:
        self.fonts = fonts
        self.pages: list[Image.Image] = []
        self._font_cache: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}
        self._new_page()

    def font(self, size: int, bold: bool) -> ImageFont.FreeTypeFont:
        key = (size, bold)
        if key not in self._font_cache:
            path = self.fonts.bold if bold else self.fonts.regular
            self._font_cache[key] = ImageFont.truetype(str(path), size)
        return self._font_cache[key]

    def _new_page(self) -> None:
        page = Image.new("L", (PAGE_W, PAGE_H), 255)
        self.pages.append(page)
        self.draw = ImageDraw.Draw(page)
        self.y = float(MARGIN)

    def ensure(self, height: float) -> None:
        if self.y + height > PAGE_H - MARGIN:
            self._new_page()

    def wrap(self, text: str, font: ImageFont.FreeTypeFont, width: float) -> list[str]:
        lines: list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if current and self.draw.textlength(candidate, font=font) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        return [*lines, current] if current else lines

    def text_line(self, text: str, size: int, bold: bool, align: str) -> None:
        font = self.font(size, bold)
        line_h = size * 1.45
        content_w = PAGE_W - 2 * MARGIN
        for part in self.wrap(text, font, content_w):
            self.ensure(line_h)
            w = self.draw.textlength(part, font=font)
            x = MARGIN + {"L": 0.0, "C": (content_w - w) / 2, "R": content_w - w}[align]
            self.draw.text((x, self.y), part, font=font, fill=0)
            self.y += line_h

    def table(self, table: Table) -> None:
        size, pad = 19, 6
        content_w = PAGE_W - 2 * MARGIN
        col_w = [w * content_w for w in table.widths]
        line_h = size * 1.4
        for row_index, values in enumerate((table.header, *table.rows)):
            font = self.font(size, row_index == 0)
            cells = [
                self.wrap(v, font, cw - 2 * pad) or [""]
                for v, cw in zip(values, col_w, strict=True)
            ]
            row_h = max(len(c) for c in cells) * line_h + 2 * pad
            self.ensure(row_h)
            x = float(MARGIN)
            for lines, cw, align in zip(cells, col_w, table.aligns, strict=True):
                self.draw.rectangle((x, self.y, x + cw, self.y + row_h), outline=60, width=1)
                for k, part in enumerate(lines):
                    w = self.draw.textlength(part, font=font)
                    offset = {"L": pad, "C": (cw - w) / 2, "R": cw - w - pad}[align]
                    self.draw.text((x + offset, self.y + pad + k * line_h), part, font=font,
                                   fill=0)
                x += cw
            self.y += row_h


def _degrade(page: Image.Image, rng: random.Random) -> Image.Image:
    angle = rng.uniform(-2.0, 2.0)
    page = page.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=255)
    page = page.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.3, 0.9)))
    noise = Image.frombytes("L", page.size, rng.randbytes(page.width * page.height))
    return Image.blend(page, noise, alpha=rng.uniform(0.04, 0.08))


def render_images(blocks: list[Block], out_stem: Path, fonts: FontSet,
                  rng: random.Random) -> list[Path]:
    """Ghi `<out_stem>_p1.jpg`, `_p2.jpg`... và trả về danh sách đường dẫn."""
    pager = _Pager(fonts)
    for block in blocks:
        if isinstance(block, Spacer):
            pager.y += 22 * 1.45 * block.lines
        elif isinstance(block, Line):
            size, bold, align = _STYLES[block.style]
            pager.text_line(block.text, size, bold, align)
        elif isinstance(block, Table):
            pager.table(block)

    out_stem.parent.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for number, page in enumerate(pager.pages, start=1):
        path = out_stem.with_name(f"{out_stem.name}_p{number}.jpg")
        _degrade(page, rng).save(path, format="JPEG", quality=rng.randint(60, 82))
        paths.append(path)
    return paths
