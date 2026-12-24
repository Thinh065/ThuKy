---
title: ThưKý — Design System Contract (Editorial Financial Ops)
type: design-system
status: accepted
date: 2026-11-20
tags:
- design-system
- ui
- ux
- editorial-financial-ops
- vietnamese
permalink: thuky/design
---

# ThưKý — DESIGN.md (Design System Contract)

> Nguồn sự thật duy nhất cho toàn bộ giao diện `apps/web/`. Mọi AI coding agent và UI skill (`Animate UI`, `React Bits Free`, `Emil Kowalski`, `Impeccable`) bắt buộc tuân thủ file này trước khi tạo hoặc chỉnh sửa component. Xem thêm [[0003-ui-skill-matrix-and-stack]] và [[01-week1-pii-and-review-ui]].

## 1. Định vị thẩm mỹ
- **Phong cách:** *Editorial Financial Ops* (kết hợp bố cục làm việc của **Rossum AI**, bảng màu giấy ấm & đối soát inline của **Ramp/Brex**, cảm giác sắc & phím tắt của **Linear**).
- **Cảm giác mục tiêu:** tĩnh, tin cậy, tốc độ cao cho kế toán/thư ký duyệt hàng chục hóa đơn–hợp đồng mỗi ca. Không phải landing page tiếp thị.

## 2. Bảng màu (Semantic Tokens)

### Light Mode (mặc định giờ hành chính)
- `--bg-canvas`: `#EFEFED` (nền "mặt bàn" phía sau tờ PDF A4 trắng)
- `--bg-app`: `#FAFAF9` (nền giấy ấm của workspace & inspector)
- `--bg-surface`: `#FFFFFF` (tờ giấy chứng từ, input đang focus, popover)
- `--bg-subtle`: `#F4F4F2` (header bảng, hover row, rail trái)
- `--border-hairline`: `#E4E4E0` (viền `1px`, không dùng shadow dày)
- `--border-strong`: `#D1D1CB`
- `--text-primary`: `#18181B` (mực than)
- `--text-secondary`: `#52525B`
- `--text-muted`: `#71717A`
- `--accent-primary`: `#115E59` (xanh ngọc đậm cho CTA chính duy nhất: `Duyệt & Xuất`)
- `--accent-primary-hover`: `#0F766E`
- `--pii-bg`: `#FEF3C7` / `--pii-fg`: `#92400E` / `--pii-border`: `#F59E0B` (dành riêng cho lớp che PII & cảnh báo cần người kiểm)
- `--status-ok`: `#15803D` (chấm 6px xác thực đạt)
- `--status-err`: `#B91C1C` (lệch toán / vi phạm luật thương mại)

### Dark Mode (tùy chọn làm đêm)
- `--bg-canvas`: `#0D0E10`
- `--bg-app`: `#131417`
- `--bg-surface`: `#1A1C20`
- `--bg-subtle`: `#22252B`
- `--border-hairline`: `#272A30`
- `--text-primary`: `#F4F4F5`
- `--text-secondary`: `#A1A1AA`
- `--accent-primary`: `#14B8A6`

## 3. Typography (Bắt buộc chuẩn dấu tiếng Việt)
- **UI & Văn bản tiếng Việt:** `Be Vietnam Pro`, fallback `Plus Jakarta Sans`, `Inter`, `system-ui`. Tuyệt đối không dùng font thiếu dấu ghép (`ệ`, `ổ`, `ữ`, `ắ`).
- **Số liệu, Mã định danh & Token PII:** `JetBrains Mono`, fallback `Geist Mono`, `ui-monospace`.
  - Bắt buộc bật `font-variant-numeric: tabular-nums` cho mọi số tiền VND, số lượng, đơn giá, MST, CCCD, STK, ngày tháng.
  - Số tiền căn phải, hiển thị phân cách nghìn kiểu Việt (`5.076.000 đ`), lưu raw `int` trong JSON khớp `eval/thuky_eval/schemas.py`.
- **Thang cỡ chữ:** `12px` (meta/caption tối thiểu), `13px` (nhãn trường, ô bảng), `14px` (giá trị input), `16px` (tiêu đề panel), `20px` (tiêu đề trang). Không in đậm toàn bộ màn hình.

## 4. Bố cục chuẩn cho màn hình Review (Split-Pane 3 vùng)
1. **Queue Rail (trái, thu gọn `52px` ↔ `236px`):** danh sách hồ sơ đang chờ duyệt, chỉ hiện mã hồ sơ, tên đối tác, số tiền tổng và 1 chấm trạng thái `6px`.
2. **Document Stage (giữa, kéo giãn ~54%):** nền `--bg-canvas`, trang PDF/ảnh scan A4 trắng đặt giữa có bóng đổ cực mảnh (`0 1px 3px rgba(0,0,0,0.08)`). Thanh công cụ nổi dạng pill ở đáy canvas: Zoom (`- / 100% / +`), **Xoay 90°** (bắt buộc cho ảnh scan chụp lệch), Tăng tương phản, Đổi trang.
3. **Extraction Inspector (phải, kéo giãn ~46%):**
   - Nhóm trường gọn: `Định danh` → `Bên bán / Bên mua` → `Bảng hàng hóa (inline edit)` → `Tổng cộng & Đối soát`.
   - **Sticky footer** ở đáy cột phải luôn ghim tổng tiền, trạng thái đối soát (`subtotal + vat == total`, `penalty_rate <= 8%`) và nút `Duyệt & Xuất (Ctrl+Enter)`.
   - **Bidirectional Grounding:** focus ô nào bên phải → canvas tự cuộn tới đúng dòng `source_quote` và vẽ viền mỏng `1.5px`.

## 5. Tương tác & Chuyển động (Emil Kowalski + Animate UI + React Bits Free)
- **Thời lượng chuẩn:** `150ms–220ms`, `cubic-bezier(0.22, 1, 0.36, 1)` (ease-out). Tôn trọng `prefers-reduced-motion`.
- **Signature interaction (`DecryptedText` — React Bits Free):** khi bật công tắc `Chế độ che PII (M)` (dùng để kiểm tra gói tin gửi LLM hoặc chia sẻ màn hình không lộ CCCD/STK), mọi giá trị PII chạy hiệu ứng scramble gọn `~200ms` sang `[TEN_1]`, `[CCCD_1]`, `[MST_1]`, `[STK_1]`, `[SDT_1]`, `[EMAIL_1]`, `[DIACHI_1]`.
- **4 component React Bits Free được phép dùng:** `DecryptedText` (PII toggle), `CountUp` (số tiền/chỉ số), `SpotlightCard` opacity `≤ 0.06` (vùng thả upload file), `AnimatedList` (hồ sơ mới vào Queue Rail).
- **Lõi tương tác:** `shadcn/ui` + `Animate UI` (`Tabs`, `Sheet` mở PII Vault, `Switch`, `Tooltip`, `Accordion`).
- **Phím tắt bắt buộc:**
  - `J` / `K`: chuyển hồ sơ trước / sau trong hàng đợi
  - `Tab` / `Enter`: xác nhận trường hiện tại & nhảy trường kế tiếp
  - `M`: bật / tắt chế độ che PII (`DecryptedText`)
  - `Ctrl/Cmd + K`: Command Palette tìm nhanh theo MST, tên công ty, số hóa đơn/hợp đồng
  - `Ctrl/Cmd + Enter`: duyệt hồ sơ & nạp hồ sơ kế tiếp
  - `R`: xoay ảnh scan 90°
  - `?`: bật/tắt bảng phím tắt

## 6. Danh sách cấm (Anti-Slop Rules)
- Cấm gradient tím–xanh neon, nền WebGL 3D (`Scroll World`, `Canvas UI`), hiệu ứng chuột bay bướm trong workspace.
- Cấm card lồng trong card (> 1 cấp khung viền).
- Cấm nhồi badge to nhiều màu cho từng trường — chỉ dùng chấm trạng thái `6px` + cảnh báo inline mảnh khi thật sự có lỗi.
- Cấm bật popup modal chặn màn hình khi lệch công thức — báo inline ngay dưới dòng tổng kèm nút sửa 1 bấm.
- Cấm bất kỳ animation nào chặn thao tác `Tab`/`Enter` liên tục của người dùng.