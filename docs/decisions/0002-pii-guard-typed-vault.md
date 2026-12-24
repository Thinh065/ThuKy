---
title: ADR-0002 Thiết kế packages/pii_guard theo Typed Placeholder Vault
type: decision
status: accepted
date: 2026-11-20
tags:
- security
- pii-guard
- privacy
- llm
- vietnam
permalink: thuky/decisions/0002-pii-guard-typed-vault
---

# ADR-0002: `packages/pii_guard` — Typed Placeholder Vault (không dùng AES blob)

## Bối cảnh
`ThưKý` trích xuất dữ liệu có cấu trúc từ hóa đơn GTGT và hợp đồng thương mại tiếng Việt chứa 7 loại PII nhạy cảm (`TEN`, `CCCD`, `SDT`, `MST`, `STK`, `EMAIL`, `DIACHI`) định nghĩa trong `eval/thuky_eval/schemas.py`. Mục tiêu là **0 byte PII thật rời máy khi gọi Cloud LLM**.

## Quyết định
1. **Không dùng mã hóa AES-CBC blob kiểu mặc định của Microsoft Presidio** vì chuỗi mã hóa dài vô nghĩa phá vỡ khả năng hiểu ngữ cảnh và trích xuất JSON của LLM.
2. Dùng **Typed Placeholder Vault cục bộ**: thay từng thực thể PII bằng token giữ nguyên loại ngữ nghĩa và chỉ số nhất quán trong cùng tài liệu:
   - `[TEN_1]`, `[CCCD_1]`, `[SDT_1]`, `[MST_1]`, `[STK_1]`, `[EMAIL_1]`, `[DIACHI_1]`.
   - Cùng một giá trị xuất hiện nhiều nơi (ví dụ tên người đại diện ở đầu hợp đồng và dòng chữ ký cuối trang) bắt buộc nhận **cùng 1 token** (`[TEN_1]`).
3. **Bộ phát hiện lai (Hybrid Detector, 0 phụ thuộc nặng ở tuần 1):**
   - Ưu tiên 1: `EMAIL` và các mẫu **có neo ngữ cảnh tiếng Việt** (`Mã số thuế:`, `Số CCCD:`, `Số tài khoản:`, `Điện thoại:`, `Địa chỉ:`, `Họ tên người mua hàng:`, `Đại diện: Ông/Bà ...`, `Người bán hàng ...:`).
   - Ưu tiên 2: mẫu đứng độc lập hợp lệ (MST chi nhánh 10-3, CCCD 12 số mã tỉnh `001–096`, SĐT VN `+84`/`0x`, địa chỉ chuẩn VN).
   - Ưu tiên 3: **lan truyền lặp lại (repeat propagation)** cho mọi giá trị đã phát hiện ở bước trên trong cùng văn bản, xử lý thêm trường hợp dòng địa chỉ bị ngắt dòng khi đọc PDF bằng `pypdf`.
4. **Giải mã đệ quy (`unmask_data`):** phục hồi tự động token trong mọi cấu trúc JSON lồng nhau, kể cả bọc `{"value": "[TEN_1]", "source_quote": "Đại diện: Ông [TEN_1]"}`.
5. **Ảnh scan (`images/*.jpg`):** bắt buộc OCR cục bộ (Docling / RapidOCR / PaddleOCR) → chạy `pii_guard.mask()` trên text OCR trước khi gửi LLM, không gửi ảnh gốc chứa CCCD/STK lên Vision LLM cloud.

## Cổng chất lượng (Quality Gate)
- Recall PII đo trên toàn bộ 40 hồ sơ giả (`eval/data`) phải đạt **>= 99%** trước khi nối bước trích xuất LLM ở tuần 2.

## Quan hệ
- implements [[01-week1-pii-and-review-ui]]
- relates_to [[0001-memory-and-architecture]]