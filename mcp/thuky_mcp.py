"""MCP Server chuẩn JSON-RPC 2.0 (stdio) cho ThưKý — luôn bọc `pii_guard` trước khi trả dữ liệu.

Chạy độc lập:
  uv run python mcp/thuky_mcp.py

Công cụ cung cấp:
  - thuky_mask_pii: che 7 loại PII tiếng Việt thành [KIND_n]
  - thuky_extract_safe: trích xuất hóa đơn/hợp đồng chỉ trả `masked_fields` + kết quả đối soát
  - thuky_reconcile_check: kiểm tra chéo số học hóa đơn & trần phạt 8% Luật Thương mại
"""

from __future__ import annotations

import json
import sys
from typing import Any

from pii_guard import mask_text
from thuky_api.extract import extract_document
from thuky_api.reconcile import reconcile
from thuky_api.schemas import DocType

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "thuky_mask_pii",
        "description": (
            "Phát hiện và che 7 loại PII tiếng Việt (TEN, CCCD, SDT, MST, STK, EMAIL, DIACHI) "
            "thành token [KIND_n] an toàn trước khi đưa vào prompt LLM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Văn bản tiếng Việt cần che PII"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "thuky_extract_safe",
        "description": (
            "Phân loại và trích xuất hóa đơn/hợp đồng tiếng Việt ở chế độ an toàn PII: "
            "chỉ trả về `masked_fields` (không lộ dữ liệu thật) kèm cảnh báo đối soát."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Nội dung văn bản hóa đơn hoặc hợp đồng"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "thuky_reconcile_check",
        "description": (
            "Kiểm tra chéo số học hóa đơn (SL×đơn giá, subtotal+VAT=total) "
            "hoặc quy tắc hợp đồng (phạt vi phạm ≤ 8% Luật Thương mại, khoảng ngày)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "doc_type": {"type": "string", "enum": ["invoice", "contract"]},
                "fields": {"type": "object", "description": "JSON các trường đã trích xuất"},
            },
            "required": ["doc_type", "fields"],
        },
    },
]


def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "thuky_mask_pii":
        res = mask_text(str(arguments.get("text", "")))
        return {
            "masked_text": res.masked_text,
            "pii_count": len(res.vault),
            "tokens": [
                {"token": tok, "kind": res.vault.token_to_kind[tok]}
                for tok in res.vault.token_to_value
            ],
        }

    if name == "thuky_extract_safe":
        outcome = extract_document(str(arguments.get("text", "")), mode="rule")
        return {
            "doc_type": outcome.doc_type,
            "extractor_used": outcome.extractor_used,
            "pii_masked_count": len(outcome.mask_result.vault),
            "masked_fields": outcome.masked_fields,
            "checks": [c.model_dump() for c in outcome.checks],
        }

    if name == "thuky_reconcile_check":
        doc_type_raw = str(arguments.get("doc_type", "invoice"))
        doc_type: DocType = "contract" if doc_type_raw == "contract" else "invoice"
        fields = arguments.get("fields")
        if not isinstance(fields, dict):
            raise ValueError("`fields` phải là JSON object.")
        checks = reconcile(doc_type, fields)
        return {"doc_type": doc_type, "checks": [c.model_dump() for c in checks]}

    raise ValueError(f"Không hỗ trợ tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "thuky-mcp", "version": "0.1.0"},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        try:
            payload = handle_tool_call(
                str(params.get("name", "")),
                params.get("arguments") or {},
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, ensure_ascii=False, indent=2),
                        }
                    ],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Lỗi: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": str(exc)},
            }
            sys.stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
