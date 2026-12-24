# ThưKý — Trợ lý giấy tờ an toàn cho văn phòng Việt

Trợ lý nạp hóa đơn GTGT và hợp đồng thương mại tiếng Việt (PDF + ảnh scan), **che PII cục bộ trước khi gọi LLM** (`packages/pii_guard`), trích xuất cấu trúc có trích dẫn nguồn (`source_quote`), đối soát số học/pháp lý tự động, duyệt trên giao diện 3 cột kéo giãn (`apps/web`) và xuất phiếu Word `.docx` / Excel `.csv` / JSON.

## Kiến trúc thư mục

- `packages/pii_guard/` — Phát hiện 7 loại PII Việt (`TEN`, `CCCD`, `SDT`, `MST`, `STK`, `EMAIL`, `DIACHI`), thay bằng token `[KIND_n]` + `PiiVault` cục bộ và giải mã đệ quy `unmask_data()`.
- `apps/api/` — FastAPI backend: nạp PDF (`pypdf`) & OCR ảnh scan cục bộ (`rapidocr` Latin v5 + bù góc nghiêng), mã hóa `pii_vault` at-rest (`Encrypt-then-MAC`), lưu SQLite + đồng bộ Supabase tùy chọn, trích xuất (`rule-local-v1` mặc định hoặc LLM OpenAI-compatible qua `.env`), đối soát, Audit Log, xuất `.docx`/`.csv`/`.json` và bắn webhook `n8n` khi duyệt.
- `apps/web/` — Next.js 15 + React 19 + Tailwind + `motion` + `react-resizable-panels` + `cmdk` + `sonner` theo [docs/DESIGN.md](docs/DESIGN.md).
- `eval/` — Bộ sinh 40 hồ sơ giả (20 hóa đơn, 20 hợp đồng, 14 bộ ảnh scan) và bộ chấm accuracy + PII recall.
- `supabase/migrations/` — Schema Postgres + RLS tách riêng `pii_vault`.
- `templates/` — Quy chuẩn xuất Word `.docx` (Nghị định 30/2020/NĐ-CP) và Excel `.csv` UTF-8 BOM.
- `mcp/` — MCP Server JSON-RPC 2.0 bọc `pii_guard` cho Claude Desktop / Cursor / Codex.
- `n8n/` — 2 workflow sẵn sàng import (`intake-to-thuky.json`, `approved-to-archive.json`).
- `scripts/` — [start-dev.ps1](scripts/start-dev.ps1) khởi chạy nhanh cả API + Web trên Windows.
- `docs/` — Kho trí nhớ dự án sống chung với Git (`DESIGN.md`, `decisions/`, `features/`, `lessons/`, [DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md)).

## Chạy nhanh (0 cần điền API key hay DB)

```powershell
# Bật cả Backend (:8000) và Web UI (:3000) bằng 1 lệnh:
powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1
```

Hoặc chạy thủ công:
```powershell
uv run python -m tasks check                   # ruff + mypy + pytest toàn repo
uv run python -m tasks data                    # sinh 40 hồ sơ giả + 14 bộ ảnh scan
uv run python -m tasks baseline --with-images  # chấm điểm PDF + ảnh scan + PII recall
uv run python -m tasks api                     # bật Backend (:8000)
npm --prefix apps\web run dev                  # bật Web UI (:3000)
```

## Cấu hình thêm LLM / Supabase / Bảo mật / n8n
Sao chép [.env.example](.env.example) → `.env` (và `apps/web/.env.local.example` → `apps/web/.env.local`) rồi xem hướng dẫn từng biến tại [docs/DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md).
