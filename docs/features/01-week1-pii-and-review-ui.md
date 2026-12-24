---
title: Tuần 1 — PII Guard, Tasks CLI, Eval PII Recall & Preview UI v2
type: feature
status: done
date: 2026-11-20
tags:
- week-1
- pii-guard
- eval
- ui-preview
permalink: thuky/features/01-week1-pii-and-review-ui
---

# Tuần 1: Lõi an toàn PII + Cổng đo chất lượng + Chốt mặt tiền v2

## Phạm vi hoàn thành
1. **Khung bộ nhớ `docs/`:** `DESIGN.md`, ADR-0001..0003, sổ `docs/lessons/`.
2. **`packages/pii_guard/`:**
   - Phát hiện đủ 7 loại PII (`TEN`, `CCCD`, `SDT`, `MST`, `STK`, `EMAIL`, `DIACHI`).
   - `mask(text)` → `MaskResult(masked_text, vault, matches)`.
   - `unmask(text, vault)` và `unmask_data(obj, vault)` cho JSON trích xuất có bọc `{"value", "source_quote"}`.
   - Unit tests + kiểm chứng recall trên văn bản trích từ 40 PDF giả (`pypdf`).
3. **`tasks.py` & `eval/thuky_eval/evaluate.py`:**
   - Cung cấp CLI `uv run python -m tasks data | pii | eval | check`.
   - Hoàn thiện chấm **PII recall** (thay trạng thái `planned`) trong `evaluate.py`, hỗ trợ ngưỡng `--pii-fail-under`.
4. **Preview UI v2:** dựng bản HTML tương tác theo đúng [[DESIGN]] (bố cục 3 cột kéo giãn kiểu Rossum, nền giấy ấm Ramp, hiệu ứng `DecryptedText` khi bật/tắt PII, bảng hàng hóa inline + sticky footer, phím tắt `J`/`K`/`Tab`/`M`/`R`/`Ctrl+K`/`Ctrl+Enter`/`?`).

## Tiêu chí nghiệm thu
- `pytest` xanh 100%, `ruff check` sạch, `mypy` sạch.
- `uv run python -m tasks pii` đạt **PII recall >= 99%** trên đủ 40 hồ sơ giả (`invoice-001..020`, `contract-001..020`).

## Quan hệ
- governed_by [[0001-memory-and-architecture]]
- governed_by [[0002-pii-guard-typed-vault]]
- governed_by [[0003-ui-skill-matrix-and-stack]]