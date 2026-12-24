# Workflow tự động hóa `n8n/`

1. [intake-to-thuky.json](intake-to-thuky.json): import vào n8n (`Workflows → Import from File`).
   - Nhận file PDF từ Webhook (có thể đổi node đầu thành Gmail Trigger / Google Drive Trigger / Local File Trigger).
   - Đẩy binary PDF tới `POST /api/documents/upload` của `thuky-api`.
   - Rẽ nhánh theo `status === "needs_review"` để gửi cảnh báo (không nhúng PII thật vào tin nhắn) tới Telegram / Slack / Zalo OA.
2. [approved-to-archive.json](approved-to-archive.json): import vào n8n rồi điền Production Webhook URL vào `THUKY_N8N_APPROVE_WEBHOOK_URL` trong `.env`.
   - Khi kế toán bấm **Duyệt & tiếp (`Ctrl+Enter`)**, `thuky-api` bắn sự kiện `document.approved` (chỉ gồm `masked_fields` + kiểm tra đối soát, kèm chữ ký HMAC `X-Thuky-Signature` nếu đặt `THUKY_N8N_WEBHOOK_SECRET`).
   - Workflow tự gọi `GET /api/documents/{doc_id}/export/docx?masked=true` để lưu trữ phiếu Word và gửi thông báo hoàn tất.

## Biến môi trường cần đặt trong n8n
- `THUKY_API_URL`: địa chỉ `thuky-api` (vd: `http://127.0.0.1:8000` hoặc `http://host.docker.internal:8000` nếu n8n chạy Docker).
- `THUKY_API_TOKEN`: điền khớp `THUKY_API_TOKEN` trong `.env` nếu có bật bảo vệ API.
