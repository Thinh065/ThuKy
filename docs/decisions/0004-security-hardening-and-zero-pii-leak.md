---
title: ADR-0004 Gia cố bảo mật API, Upload, SQLite & Chống rò rỉ PII thứ cấp
type: decision
status: accepted
date: 2026-11-20
tags:
- security
- pii-guard
- xss
- sqlite
- crypto
- audit
permalink: thuky/decisions/0004-security-hardening-and-zero-pii-leak
---

# ADR-0004: Gia cố bảo mật toàn tuyến (API, Upload, SQLite, Export, Webhook, MCP)

## Bối cảnh
Sau khi dựng đầy đủ luồng nạp file, sửa tay inline trên UI, đối soát và đồng bộ Supabase/n8n/MCP, đợt kiểm toán theo `security-audit` chỉ ra 7 bề mặt rủi ro thực tế cần khóa cứng trước khi bàn giao.

## Quyết định đã áp dụng
1. **Xác thực header-only (`apps/api/src/thuky_api/main.py` & `apps/web/src/lib/api.ts`):**
   - Gỡ bỏ hoàn toàn nhận token qua query string (`?token=`) để tránh rò rỉ vào lịch sử trình duyệt, log proxy và `Referer`.
   - Frontend tải tệp gốc và xuất `.docx`/`.csv`/`.json` bằng `fetch` kèm header `X-API-Key` và Blob URL (`URL.createObjectURL`), tự giải phóng sau khi dùng.
   - Bổ sung header `x-api-key` vào `n8n/intake-to-thuky.json`.
2. **Chống Stored XSS & Upload abuse (`main.py`):**
   - Chỉ cho phép đuôi tệp `.pdf`, `.jpg`, `.jpeg`, `.png`, `.webp`, `.tif`, `.tiff`, `.txt`; chặn `text/html`, `image/svg+xml`, `application/javascript` (`HTTP 415`), kiểm tra chữ ký magic bytes PDF (`HTTP 422`), giới hạn `20 MB` (`HTTP 413`), và làm sạch tên tệp chặn path traversal (`../`, `\`, ký tự điều khiển).
   - `GET /api/documents/{doc_id}/file` trả `X-Content-Type-Options: nosniff`, `Content-Security-Policy: sandbox`, `Cache-Control: no-store`.
   - Khóa chặt CORS `allow_methods` / `allow_headers` thay cho wildcard `*`.
3. **Chặn 3 đường rò rỉ PII thứ cấp (`store.py`, `reconcile.py`):**
   - Khi người dùng sửa tay trường PII sang giá trị mới trên UI, `_remask_fields()` tự đăng ký giá trị mới vào `PiiVault` và che thành `[KIND_n]` trước khi xuất `masked=true`, đồng bộ Supabase hoặc bắn webhook n8n.
   - `reconcile.py` không nhúng giá trị thô của CCCD/MST vào `ReconcileCheck.detail` (chỉ báo độ dài/định dạng) và `store.py` / `main.py` che bổ sung `_mask_checks()` + `_mask_filename()` trước khi ghi `audit_logs`, Supabase và webhook.
4. **Mã hóa toàn diện at-rest trong SQLite (`store.py` & `crypto.py`):**
   - Khi có `THUKY_VAULT_SECRET`, mã hóa `v1:` Encrypt-then-MAC (PBKDF2-HMAC-SHA256 100k vòng + CTR + HMAC-SHA256) không chỉ cho `pii_vault.vault_json` mà cả `documents.raw_text` và `documents.fields_json`. Bật `PRAGMA foreign_keys = ON`.
5. **Chống CSV formula injection & SSRF webhook (`exporter.py`, `webhook.py`):**
   - Trung hòa ô CSV bắt đầu bằng `=`, `+`, `-`, `@` bằng dấu nháy đơn `'`.
   - `webhook.py` chỉ chấp nhận scheme `http`/`https` và tắt tự động theo dõi redirect (`follow_redirects=False`).

## Bằng chứng kiểm chứng
- Bộ test hồi quy `test_security_hardening_uploads_edited_pii_sqlite_and_csv` trong `apps/api/tests/test_api.py` xanh 100%.

## Quan hệ
- extends [[0002-pii-guard-typed-vault]]
- relates_to [[0001-memory-and-architecture]]
- verified_by [[02-phase2-ui-polish-and-e2e-qa]]