# ThưKý MCP Server (`mcp/`)

MCP server chuẩn JSON-RPC 2.0 qua stdio giúp Claude Desktop, Cursor, Codex hoặc Antigravity gọi thẳng năng lực `pii_guard` + trích xuất + đối soát của `ThưKý` mà **không bao giờ rò rỉ CCCD/STK/SĐT thật** sang model ngoài.

## Cài đặt
Gộp nội dung [mcp_config.example.json](mcp_config.example.json) vào file cấu hình MCP của client AI:
- `thuky_mask_pii(text)` — che 7 loại PII tiếng Việt ra `[KIND_n]`
- `thuky_extract_safe(text)` — trích xuất hóa đơn/hợp đồng chỉ trả `masked_fields` + kết quả đối soát
- `thuky_reconcile_check(doc_type, fields)` — kiểm toán số học hóa đơn & trần phạt 8% Luật Thương mại
