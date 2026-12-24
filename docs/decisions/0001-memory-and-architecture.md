---
title: ADR-0001 Kiến trúc bộ nhớ 3 lớp & đường dài cho ThưKý
type: decision
status: accepted
date: 2026-11-20
tags:
- architecture
- memory
- basic-memory
- graphify
- postgres
permalink: thuky/decisions/0001-memory-and-architecture
---

# ADR-0001: Kiến trúc bộ nhớ 3 lớp sống chung với Git

## Bối cảnh
Dự án `ThưKý` cần chạy đường dài từ tuần 0 đến v1.0 qua nhiều phiên làm việc với AI coding agents (Antigravity, Claude Code, Codex) trên Windows, yêu cầu **0 đồng phí bản quyền/cloud**, không phụ thuộc Docker/Neo4j nặng máy cho tác vụ dev, và không mất ký ức khi đổi máy hoặc đổi agent.

## Quyết định
Áp dụng mô hình **3 lớp tách biệt vai trò**:

1. **Lớp ký ức & quyết định dev (`Basic Memory MCP` trỏ thẳng vào `C:\Code\thuky\docs\`):**
   - Toàn bộ quyết định (`docs/decisions/`), đặc tả (`docs/features/`), hệ thiết kế (`docs/DESIGN.md`) và bài học lỗi (`docs/lessons/`) là file Markdown có `[[wikilink]]` nằm ngay trong Git.
   - AI agent tự ghi/tìm qua MCP (`write_note`, `search_notes`, `build_context`) với 0 token API phụ; con người đọc/sửa/review trực tiếp bằng VS Code hoặc Obsidian.
2. **Lớp bản đồ mã nguồn (`Graphify`):**
   - Dùng `Graphify` (`Tree-sitter` AST, 0 token API) sinh `graphify-out/` (đưa vào `.gitignore`), chạy `graphify update .` sau mỗi cột mốc/tính năng lớn để tra cấu trúc gọi hàm mà không grep mò cả repo.
3. **Lớp dữ liệu nghiệp vụ runtime của sản phẩm (`Supabase Postgres`):**
   - Dữ liệu thật của người dùng (`companies`, `contracts`, `invoices`, `pii_vault`, `audit_logs`) nằm trong Postgres chuẩn hóa có RLS (`supabase/migrations/`), không trộn lẫn với bộ nhớ dev. Chỉ cân nhắc gắn `Cognee` local sau khi v1 ổn định nếu cần hỏi đáp tự do xuyên hàng nghìn PDF.

## Hướng dẫn cấu hình nhanh (100% miễn phí)
- **Basic Memory MCP** (`https://github.com/basicmachines-co/basic-memory`, AGPL-3.0 local):
  ```bash
  uv tool install basic-memory
  basic-memory project add thuky C:\Code\thuky\docs
  basic-memory project default thuky
  ```
  Khai báo MCP server chạy `basic-memory mcp` (không cần bật cloud sync).
- **Graphify** (chạy sau khi có code Python/TS):
  ```bash
  graphify .
  # các lần sau khi sửa code:
  graphify update .
  ```

## Quan hệ
- relates_to [[DESIGN]]
- informs [[0002-pii-guard-typed-vault]]
- informs [[0003-ui-skill-matrix-and-stack]]
- guides [[01-week1-pii-and-review-ui]]