"""Vẽ bố cục thành PDF có chữ (text layer) bằng fpdf2."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from thuky_eval.fonts import FontSet
from thuky_eval.layout import Block, Line, Spacer, Table

# style → (cỡ chữ pt, đậm, căn lề)
_STYLES: dict[str, tuple[float, bool, str]] = {
    "title": (15, True, "C"),
    "center": (11, False, "C"),
    "center_bold": (11, True, "C"),
    "heading": (10.5, True, "L"),
    "body": (10.5, False, "L"),
    "right": (10.5, False, "R"),
    "right_bold": (11, True, "R"),
    "small": (9, False, "C"),
}
_ALIGN_NAMES = {"L": "LEFT", "C": "CENTER", "R": "RIGHT"}
_FIXED_DATE = datetime(2026, 1, 1, tzinfo=timezone.utc)  # để file PDF ổn định giữa các lần chạy


def render_pdf(blocks: list[Block], path: Path, fonts: FontSet, title: str) -> None:
    pdf = FPDF(format="A4")
    pdf.set_creation_date(_FIXED_DATE)
    pdf.set_title(title)
    pdf.set_author("ThưKý – dữ liệu giả")
    pdf.add_font("Body", "", str(fonts.regular))
    pdf.add_font("Body", "B", str(fonts.bold))
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    for block in blocks:
        if isinstance(block, Spacer):
            pdf.ln(6 * block.lines)
        elif isinstance(block, Line):
            size, bold, align = _STYLES[block.style]
            pdf.set_font("Body", "B" if bold else "", size)
            pdf.multi_cell(0, size * 0.55, block.text, align=align, new_x=XPos.LMARGIN,
                           new_y=YPos.NEXT)
        elif isinstance(block, Table):
            pdf.set_font("Body", "", 9.5)
            with pdf.table(
                col_widths=block.widths,
                text_align=tuple(_ALIGN_NAMES[a] for a in block.aligns),
                line_height=5.5,
                first_row_as_headings=True,
            ) as table:
                header = table.row()
                for cell in block.header:
                    header.cell(cell)
                for values in block.rows:
                    row = table.row()
                    for cell in values:
                        row.cell(cell)
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(path))
