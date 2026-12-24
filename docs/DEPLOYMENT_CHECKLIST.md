---
title: ThưKý — Danh mục cấu hình & triển khai thực tế
type: runbook
status: active
date: 2026-11-20
tags:
- deployment
- env
- security
- supabase
- n8n
- mcp
permalink: thuky/deployment-checklist
---

# ThưKý — Danh mục cấu hình & thông tin anh cần điền trước khi chạy thật

> **Mặc định chạy ngay trên máy (0 cần điền gì):** hệ thống tự dùng **SQLite cục bộ** (`.thuky_data/thuky.db`) + bộ trích xuất **`rule-local-v1`** (0 API key) + **RapidOCR** cục bộ (`latin_PP-OCRv5` đã tải sẵn). Tham chiếu kiến trúc: [[0001-memory-and-architecture]] · [[0002-pii-guard-typed-vault]] · [[DESIGN]].

---

## 1. Bảng các biến cần điền trong `.env` (sao chép từ `.env.example`)

| Mục | File cấu hình | Biến môi trường | Bắt buộc? | Cách lấy / Giá trị mẫu |
|---|---|---|---|---|
| **Mã hóa PII Vault** | `.env` | `THUKY_VAULT_SECRET` | **Rất nên điền** khi dùng thật | Chạy `python -c "import secrets; print(secrets.token_urlsafe(32))"` rồi dán vào. Bật mã hóa `v1:` Encrypt-then-MAC cho toàn bộ `pii_vault`, `raw_text` và `fields_json` trong SQLite/Supabase. |
| **Bảo vệ API nội bộ** | `.env` & `apps/web/.env.local` | `THUKY_API_TOKEN` & `NEXT_PUBLIC_API_TOKEN` | Tùy chọn *(bật nếu mở LAN/Internet)* | Đặt 1 chuỗi ngẫu nhiên khớp nhau giữa backend và frontend (truyền qua header `X-API-Key`, không dùng query string). Để trống khi chỉ chạy `127.0.0.1`. |
| **CORS tên miền Web** | `.env` | `THUKY_CORS_ORIGINS` | Tùy chọn | Mặc định `http://localhost:3000,http://127.0.0.1:3000`. Thêm tên miền thật khi deploy (vd: `https://thuky.congty.vn`). |
| **Nối LLM trích xuất (tùy chọn)** | `.env` | `THUKY_LLM_BASE_URL`, `THUKY_LLM_API_KEY`, `THUKY_LLM_MODEL` | Tùy chọn *(để trống = chạy `rule-local-v1`)* | **Ollama local:** `http://127.0.0.1:11434/v1`, key `ollama`, model `qwen2.5:7b` · **9Router cục bộ:** `http://127.0.0.1:20128/v1` · **Gemini OpenAI:** `https://generativelanguage.googleapis.com/v1beta/openai`, model `gemini-2.5-flash` · **OpenAI:** `https://api.openai.com/v1`, model `gpt-4o-mini`. *(Lưu ý: LLM chỉ nhận văn bản đã che PII `[TEN_1]`, `[CCCD_1]`.)* |
| **Đồng bộ Supabase Postgres** | `.env` | `THUKY_SUPABASE_URL`, `THUKY_SUPABASE_SERVICE_ROLE_KEY`, `THUKY_SUPABASE_OWNER_ID` | Tùy chọn *(để trống = chạy SQLite cục bộ)* | 1. Tạo project trên Supabase. 2. Chạy SQL trong `supabase/migrations/0001_init.sql` ở SQL Editor. 3. Lấy **Project URL** + **service_role key** (Settings → API) và **User UUID** (Authentication → Users). |
| **Webhook n8n sau khi duyệt** | `.env` | `THUKY_N8N_APPROVE_WEBHOOK_URL`, `THUKY_N8N_WEBHOOK_SECRET` | Tùy chọn | Import `n8n/approved-to-archive.json` vào n8n, lấy Production Webhook URL điền vào `.env`. Secret dùng để ký `X-Thuky-Signature`. |
| **URL API cho Frontend** | `apps/web/.env.local` | `NEXT_PUBLIC_API_URL` | Tùy chọn | Mặc định `http://127.0.0.1:8000`. Đổi sang URL backend khi deploy server riêng. |

---

## 2. Cấu hình công cụ đi kèm (nếu dùng)

1. **n8n Workflows (`n8n/`):**
   - Import [intake-to-thuky.json](../n8n/intake-to-thuky.json) (nhận file PDF → đẩy vào `/api/documents/upload` → rẽ nhánh cảnh báo).
   - Import [approved-to-archive.json](../n8n/approved-to-archive.json) (nhận sự kiện `document.approved` → tải phiếu `.docx` đã che PII → lưu trữ/thông báo).
   - Đặt biến môi trường trong n8n: `THUKY_API_URL` (vd: `http://host.docker.internal:8000`) và `THUKY_API_TOKEN` (nếu có bật).
2. **ThưKý MCP Server (`mcp/`):**
   - Gộp [mcp_config.example.json](../mcp/mcp_config.example.json) vào file cấu hình MCP của Claude Desktop / Cursor / Codex (sửa đường dẫn nếu anh di chuyển repo khỏi `C:/Code/thuky`).
3. **Bộ nhớ dự án (`Basic Memory MCP` + `Graphify`):**
   - Chạy một lần nếu muốn AI tự đọc/ghi vào `C:\Code\thuky\docs\`:
     ```powershell
     uv tool install basic-memory
     basic-memory project add thuky C:\Code\thuky\docs
     basic-memory project default thuky
     ```
   - Chạy `graphify .` (và `graphify update .` sau các đợt sửa lớn) để cập nhật bản đồ AST.

---

## 3. Lệnh vận hành hằng ngày (Windows)

```powershell
# Chạy 1 lệnh bật cả Backend (:8000) + Web UI (:3000)
powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1

# Hoặc chạy từng lệnh riêng:
uv run python -m tasks check                 # ruff + mypy + pytest toàn repo
uv run python -m tasks data                  # sinh lại 40 hồ sơ giả + 14 bộ ảnh scan
uv run python -m tasks baseline --with-images # chấm điểm cả PDF lẫn ảnh scan + PII recall
uv run python -m tasks api                   # bật Backend FastAPI (:8000)
npm --prefix apps\web run dev                # bật Web UI (:3000)
```