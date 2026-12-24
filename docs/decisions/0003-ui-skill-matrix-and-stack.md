---
title: ADR-0003 Ma trận UI Skill tinh gọn & Stack Free/MIT cho apps/web
type: decision
status: accepted
date: 2026-11-20
tags:
- ui
- ux
- design-system
- react-bits
- animate-ui
- free-oss
permalink: thuky/decisions/0003-ui-skill-matrix-and-stack
---

# ADR-0003: Ma trận UI Skill tinh gọn (5 lõi) & Stack 100% Free/MIT

## Bối cảnh
Kho tài liệu `MCP/SKILL` có hơn 14 skill/thư viện UI. Nếu bật tất cả cùng lúc sẽ gây phình context và xung đột chỉ dẫn (`bolder` vs `quieter`, landing page vs SaaS nghiệp vụ). Đồng thời dự án chỉ dùng **100% repo mã nguồn mở miễn phí**, tuyệt đối không dùng bản trả phí (React Bits Pro, SaaS trả phí).

## Quyết định — Bộ 5 lõi thực chiến theo 4 pha

1. **Pha 1 — Khóa hệ thiết kế:** `docs/DESIGN.md` (theo chuẩn Google `DESIGN.md` + profile SaaS Ops của `UI UX Pro Max`). Khóa xong 1 lần, không đổi gu giữa chừng.
2. **Pha 2 — Dựng khung & Chuyển động:**
   - Lõi UI: `Next.js` + `Tailwind` + `shadcn/ui` + **`Animate UI`** (`imskyleen/animate-ui`, Radix + Motion).
   - Gia vị có chọn lọc (**React Bits Free MIT**, `DavidHDev/react-bits`): chỉ dùng đúng 4 component — `DecryptedText` (chế độ che/mở PII), `CountUp` (số tiền/chỉ số), `SpotlightCard` mỏng (dropzone tải file), `AnimatedList` (hàng đợi hồ sơ mới).
   - Chuyên dụng cho bàn duyệt chứng từ: `react-resizable-panels` (split-pane 3 vùng kiểu Rossum), `react-pdf` + `react-pdf-highlighter` (tô sáng `source_quote`), `TanStack Table` (sửa bảng hàng hóa inline + sticky footer), `cmdk` (`Ctrl+K`), `Sonner` (toast).
   - Kỷ luật: `Emil Kowalski Skills` (motion 150–220ms, không chặn phím tắt) + `Ponytail` (không over-engineer).
3. **Pha 3 — Mài giũa thẩm mỹ:** chạy **`Impeccable`** (`pbakaus/impeccable`) đúng 1 chuỗi sau khi có màn hình chạy được: `audit` → `quieter` → `typeset` → `layout` → `polish` + `SVGO` nén icon. *(Chưa cần bật `Taste Skill` full 6 bước hay `Hallmark` cho tới gần bản v1.)*
4. **Pha 4 — Kiểm chứng thật:** dùng **`Playwright MCP`** chụp 3 viewport (`1440px`, `1280px`, `768px`), kiểm bảng 20 dòng hàng hóa, nút xoay ảnh scan 90°, và chuỗi phím tắt `J`/`K`/`Tab`/`Enter`/`M`/`Ctrl+Enter`.

## 3 điểm nghẽn thực chiến ưu tiên hơn animation
- **Bảng hàng hóa dài (`LineItem`):** sửa trực tiếp trên ô + thanh tổng dính đáy (`sticky footer`) báo lệch toán inline (`subtotal + VAT != total`).
- **Ảnh scan chụp nghiêng/ngược:** thanh công cụ nổi đáy PDF có nút xoay 90° (`R`), phóng to và tăng tương phản.
- **Chế độ che nhanh PII trên màn hình (`M`):** vừa kiểm tra gói tin gửi LLM, vừa giúp kế toán chia sẻ/chụp màn hình hỏi sếp mà không lộ CCCD/STK.

## Quan hệ
- implements [[DESIGN]]
- relates_to [[0001-memory-and-architecture]]
- guides [[01-week1-pii-and-review-ui]]