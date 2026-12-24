---
title: Pha 2 & 3 — Đánh bóng UI Editorial Financial Ops & Nghiệm thu E2E trình duyệt
  thật
type: feature
status: done
date: 2026-11-20
tags:
- ui
- ux
- qa
- e2e
- responsive
- accessibility
permalink: thuky/features/02-phase2-ui-polish-and-e2e-qa
---

# Pha 2 & 3: Tái cấu trúc giao diện `apps/web` & Nghiệm thu E2E thật

## Các hạng mục đã hoàn thiện
1. **Tuân thủ [[DESIGN]] & các `SKILL.md` cốt lõi (`design-taste-frontend`, `ui-ux-pro-max`, `emil-design-eng`, `animate`, `animation-performance`, `impeccable`, `hallmark`, `break-ui`):**
   - Cố định hệ màu Editorial Financial Ops Light/Dark, nâng tương phản WCAG AA cho `--text-muted` và chữ trên nút accent Dark Mode (`--accent-fg: #042F2E` trên `#14B8A6`).
   - Nâng toàn bộ cỡ chữ tối thiểu lên `12px`, gỡ nhãn in hoa tracking thưa (`hallmark` Floor #9), bổ sung `<h1>ThưKý</h1>` cùng dấu SVG tối giản, theme hóa `::selection`, `caret-color`, `:focus-visible` và scrollbar.
   - Bổ sung Queue Rail thu gọn `52px ↔ 236px` ở desktop (`lg+`) và bố cục slide-over drawer + tab chuyển vùng (`Bản chứng từ` | `Trích xuất & Đối soát`) ở `< 1024px` (`768px` không vỡ bảng/overflow).
   - Bổ sung `Enter` nhảy trường kế tiếp, xác nhận xóa 2 bước tránh xóa nhầm, skeleton loading, `aria-label`/`htmlFor`/`role="dialog"`, tôn trọng `prefers-reduced-motion` ở `VaultSheet`, `DecryptedText`, `CountUpVnd`, `.pressable`.
   - Khắc phục 2 điểm soi ra từ ảnh chụp thật vòng 1: mở rộng cột giá trị `ExtractionInspector` (`minmax(124px,34%) minmax(0,1fr)`) và thu gọn lề A4 + `pb-24` trên `DocumentStage` để thanh pill đáy không che dòng cuối.
2. **Nghiệm thu E2E & Trình duyệt thật (Chrome Headless CDP):**
   - Luồng ảnh scan thật (`RapidOCR`) → mask PII (0 rò rỉ) → sửa inline (`PATCH`) → duyệt (`POST /approve`) → xuất `.docx` (OOXML ZIP) & `.csv` (UTF-8 BOM) → audit log đầy đủ → xóa sạch → xác nhận SQLite `v1:` trên đĩa.
   - Kiểm tra 7 ảnh chụp ở `1440×900`, `1280×800`, `768×1024` (Light + Dark) và trạng thái `Che PII + Vault Sheet`: `0` console error, `0` exception, `overflowX = false`, tải đúng `Be Vietnam Pro` + `JetBrains Mono`.

## Quan hệ
- implements [[DESIGN]]
- governed_by [[0003-ui-skill-matrix-and-stack]]
- governed_by [[0004-security-hardening-and-zero-pii-leak]]