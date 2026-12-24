"""Nạp tài liệu cục bộ: đọc text layer PDF bằng pypdf và OCR cục bộ RapidOCR (Latin/VN).

Tuyệt đối không gửi ảnh scan chứa PII thô lên Cloud Vision LLM.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

from pypdf import PdfReader


@dataclass(frozen=True)
class IngestResult:
    text: str
    page_count: int
    is_scan: bool
    engine: str


_OCR_ENGINE: Any | None = None


def ocr_available() -> bool:
    """Kiểm tra nhanh máy đã cài `rapidocr` + `onnxruntime` cục bộ hay chưa."""
    try:
        import onnxruntime  # noqa: F401
        import rapidocr  # noqa: F401
    except ImportError:
        return False
    return True


def _get_ocr_engine() -> Any | None:
    global _OCR_ENGINE
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    try:
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
    except ImportError:
        return None
    _OCR_ENGINE = RapidOCR(
        params={
            "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Rec.lang_type": LangRec.LATIN,
            "Rec.model_type": ModelType.MOBILE,
        }
    )
    return _OCR_ENGINE


def _reconstruct_lines(boxes: Any, txts: Sequence[str]) -> str:
    """Gộp các ô OCR theo dòng nhìn thấy bằng phép bù góc nghiêng (`y_deskew = y - slope * x`)."""
    if boxes is None or not txts:
        return ""
    items: list[tuple[float, float, float, float, str]] = []
    slopes: list[float] = []
    heights: list[float] = []

    for box, text in zip(boxes, txts, strict=False):
        clean = str(text).strip()
        if not clean:
            continue
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        x_mid = sum(xs) / 4.0
        y_mid = sum(ys) / 4.0
        h = max(1.0, y_max - y_min)
        heights.append(h)
        width = x_max - x_min
        if width >= 120.0:
            dx = float(box[1][0]) - float(box[0][0])
            dy = float(box[1][1]) - float(box[0][1])
            if abs(dx) > 10.0:
                slopes.append(dy / dx)
        items.append((x_min, x_max, x_mid, y_mid, clean))

    if not items:
        return ""

    slope = median(slopes) if slopes else 0.0
    med_h = median(heights) if heights else 24.0
    y_tol = max(10.0, 0.45 * med_h)

    deskewed = [
        (y_mid - slope * x_mid, x_min, x_max, text)
        for x_min, x_max, x_mid, y_mid, text in items
    ]
    deskewed.sort(key=lambda row: row[0])

    rows: list[list[tuple[float, float, float, str]]] = []
    for y_d, x_min, x_max, text in deskewed:
        placed = False
        if rows:
            prev_row = rows[-1]
            row_y = sum(c[0] for c in prev_row) / len(prev_row)
            overlaps_x = any(min(x_max, c[2]) - max(x_min, c[1]) > 8.0 for c in prev_row)
            if abs(y_d - row_y) <= y_tol and not overlaps_x:
                prev_row.append((y_d, x_min, x_max, text))
                placed = True
        if not placed:
            rows.append([(y_d, x_min, x_max, text)])

    lines: list[str] = []
    for row in rows:
        row.sort(key=lambda cell: cell[1])
        lines.append(" ".join(cell[3] for cell in row))
    return "\n".join(lines)


def _run_local_ocr(image_bytes: bytes) -> str | None:
    engine = _get_ocr_engine()
    if engine is None:
        return None
    res = engine(image_bytes)
    txts = getattr(res, "txts", None)
    boxes = getattr(res, "boxes", None)
    if not txts:
        return ""
    if boxes is not None:
        return _reconstruct_lines(boxes, txts)
    return "\n".join(str(t) for t in txts)


def ingest_image_pages(pages: Sequence[bytes]) -> IngestResult:
    """Chạy OCR cục bộ lần lượt trên nhiều trang ảnh scan của cùng một hồ sơ."""
    if not pages:
        raise ValueError("Danh sách trang ảnh scan trống.")
    texts: list[str] = []
    for page_bytes in pages:
        ocr_text = _run_local_ocr(page_bytes)
        if ocr_text is None:
            raise ValueError(
                "Ảnh scan cần OCR cục bộ (cài `rapidocr` + `onnxruntime`). "
                "ThưKý không gửi ảnh gốc chứa PII trực tiếp lên Cloud LLM."
            )
        if ocr_text.strip():
            texts.append(ocr_text.strip())
    return IngestResult(
        text="\n".join(texts),
        page_count=len(pages),
        is_scan=True,
        engine="rapidocr-latin-v5",
    )


def ingest_bytes(filename: str, payload: bytes) -> IngestResult:
    """Chuyển bytes PDF / ảnh scan / text sang chuỗi UTF-8 cục bộ trước khi qua `pii_guard`."""
    lower = filename.lower()
    if lower.endswith(".pdf") or payload.startswith(b"%PDF"):
        reader = PdfReader(io.BytesIO(payload))
        pages = [page.extract_text() or "" for page in reader.pages]
        joined = "\n".join(pages).strip()
        if joined:
            return IngestResult(
                text=joined,
                page_count=len(reader.pages),
                is_scan=False,
                engine="pypdf",
            )
        raise ValueError(
            "PDF không có lớp chữ (PDF scan). Hãy tách ảnh hoặc dùng OCR cục bộ trước khi nạp."
        )

    if lower.endswith((".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff")):
        return ingest_image_pages([payload])

    text = payload.decode("utf-8", errors="replace").strip()
    return IngestResult(text=text, page_count=1, is_scan=False, engine="plain-text")
