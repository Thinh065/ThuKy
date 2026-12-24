---
title: Sổ bài học & lỗi đã xử lý (ThưKý)
type: lessons
date: 2026-11-20
tags:
- lessons
- debugging
- memory
permalink: thuky/lessons/readme
---

# Sổ bài học — `docs/lessons/`

Mọi bug khó, lỗi môi trường Windows, hoặc edge-case của PDF/OCR tiếng Việt phải ghi ngắn gọn tại đây (hoặc bằng `Basic Memory MCP` `write_note`) theo mẫu:

```markdown
## [YYYY-MM-DD] Tiêu đề ngắn
- **Triệu chứng:** ...
- **Nguyên nhân gốc:** ...
- **Cách chặn tái diễn:** ...
- **Liên quan:** [[0002-pii-guard-typed-vault]]
```

## [2026-11-20] Ngắt dòng địa chỉ khi đọc PDF bằng `pypdf`
- **Triệu chứng:** Địa chỉ dài trong `fpdf2` (`multi_cell`) bị xuống dòng giữa đường/phường khi trích text từ PDF, khiến regex 1 dòng `Địa chỉ: (.+)` chỉ bắt nửa đầu và sót phần phường/tỉnh.
- **Nguyên nhân gốc:** `pypdf` chèn `\n` theo bố cục dòng in trên trang A4.
- **Cách chặn tái diễn:** Detector `DIACHI` trong `packages/pii_guard` cần gộp tiếp dòng nối khi dòng sau không mở đầu bằng nhãn trường mới và khớp phần nối địa giới hành chính Việt Nam.
- **Liên quan:** [[0002-pii-guard-typed-vault]]

## [2026-11-20] Giới hạn dấu ghép tiếng Việt của `RapidOCR latin_PP-OCRv5` trên ảnh scan
- **Triệu chứng:** Trên 14 bộ ảnh scan mờ/nghiêng (`eval/data/images`), `RapidOCR` + `y_deskew` đạt 100% ở các trường số (MST, CCCD, SĐT, STK, bảng tiền, ngày) nhưng bị rớt dấu ghép tiếng Việt (`ệ`, `ở`, `ữ`, `đ`), kéo độ chính xác khớp chuỗi nguyên văn xuống `55.3%` (`image/invoice 63.9%`, `image/contract 44.8%`).
- **Nguyên nhân gốc:** Mô hình nhận dạng `latin_PP-OCRv5_rec_mobile` (7.5MB) phủ chung bảng chữ cái Latin châu Âu, không huấn luyện riêng bộ dấu kép tiếng Việt; ngoài ra các dòng hợp đồng gần nhau bị gộp nhầm hàng ngang khi không kiểm tra chồng lấn trục X.
- **Cách xử lý:** Đã thêm chặn chồng lấn trục X trong `ingest.py` (`overlaps_x`) kéo `image/contract` từ `44.8% → 54.3%` và tổng `image` lên `59.6%` (`277/465`) trong khi `pdf` giữ `100%` (`1335/1335`) và `PII Guard` giữ `100%` (`453/453`, 0 rò rỉ). Khi cần kéo `image/*` lên >90% sẽ ghép `VietOCR` trên từng crop box hoặc cho LLM khôi phục dấu trên văn bản đã che PII.
- **Liên quan:** [[0002-pii-guard-typed-vault]]

## [2026-11-20] Đường rò rỉ PII thứ cấp khi sửa tay trường, reconcile detail và tên tệp có gạch dưới
- **Triệu chứng:** (1) Khi sửa tay ô CCCD/SĐT sang giá trị mới chưa có trong `PiiVault`, `_remask_fields` cũ chỉ thay chuỗi đã biết nên giá trị mới lọt ra `masked_fields`; (2) `reconcile.py` in nguyên CCCD/MST sai định dạng vào `check.detail`; (3) tên tệp dạng `079088012345_note.txt` không khớp `\b` vì `_` là ký tự từ nên lọt vào `audit_logs`.
- **Nguyên nhân gốc:** Chỉ che ở bước nạp đầu vào mà chưa chặn các điểm phát sinh chuỗi mới ở bước chỉnh sửa/đối soát/ghi log.
- **Cách chặn tái diễn:** Đăng ký trực tiếp PII mới theo khóa trường trong `_remask_fields`, bỏ giá trị thô khỏi `ReconcileCheck.detail`, lọc bỏ mọi match chứa mẫu token `[KIND_n]` trong `_replace_known_vault()` để không đăng ký ngược token vào `PiiVault`, và khóa bằng test hồi quy `test_security_hardening_uploads_edited_pii_sqlite_and_csv`.
- **Liên quan:** [[0004-security-hardening-and-zero-pii-leak]] · [[0002-pii-guard-typed-vault]]

## [2026-11-20] Toast `bottom-right` che nút CTA chính & thiếu token `accent-fg` ở Dark Mode
- **Triệu chứng:** Ảnh chụp thật trên Chrome (`1280×800` Light và `768×1024` Dark) cho thấy Sonner toast ở `bottom-right` phủ đè trực tiếp lên nút `Duyệt & tiếp`, và nút CTA nền `#14B8A6` ở Dark Mode thiếu token Tailwind `accent-fg`.
- **Nguyên nhân gốc:** Đặt vị trí toast trùng sticky footer và thiếu khai báo `"accent-fg": "var(--accent-fg)"` trong `apps/web/tailwind.config.ts`.
- **Cách chặn tái diễn:** Đặt `<Toaster position="top-center" offset={56} />`, khai báo tường minh `accent-fg` (`#FFFFFF` Light / `#042F2E` Dark), đồng bộ trạng thái `Cần kiểm` trên header Inspector, định dạng dấu chấm nghìn kiểu Việt trong `reconcile.py`, và luôn soi ảnh chụp thật ở cả 3 viewport (`1440`, `1280`, `768`) Light + Dark.
- **Liên quan:** [[DESIGN]] · [[02-phase2-ui-polish-and-e2e-qa]]