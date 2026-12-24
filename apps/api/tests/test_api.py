"""Kiểm thử end-to-end cho `thuky-api`, mã hóa PII Vault, auth token, audit log và MCP server."""

from __future__ import annotations

import asyncio
import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import httpx
import pytest
from thuky_api.config import Settings
from thuky_api.crypto import decrypt_vault_payload, encrypt_vault_payload
from thuky_api.main import create_app
from thuky_eval.documents import build_contract, build_invoice
from thuky_eval.fakers import VnFaker
from thuky_eval.fonts import find_fonts
from thuky_eval.render_pdf import render_pdf

ROOT = Path(__file__).resolve().parents[3]


def _make_settings(
    db_path: Path | None = None,
    vault_secret: str = "",
    api_token: str = "",
) -> Settings:
    return Settings(
        db_path=db_path,
        vault_secret=vault_secret,
        api_token=api_token,
        cors_origins=("http://localhost:3000",),
        llm_base_url="",
        llm_api_key="",
        llm_model="",
        supabase_url="",
        supabase_service_key="",
        supabase_owner_id="",
        n8n_approve_webhook_url="",
        n8n_webhook_secret="",
    )


def test_vault_crypto_roundtrip_and_tamper_detection() -> None:
    secret = "thuky-super-secret-test-key-32bytes"
    plain = json.dumps({"entries": [{"token": "[CCCD_1]", "value": "079088012345"}]})
    enc = encrypt_vault_payload(plain, secret)
    assert enc.startswith("v1:")
    assert "079088012345" not in enc
    assert decrypt_vault_payload(enc, secret) == plain

    # Sai khóa phải báo lỗi
    with pytest.raises(ValueError):
        decrypt_vault_payload(enc, "wrong-secret")

    # Sửa byte ciphertext phải bị từ chối bởi HMAC
    tampered = enc[:-2] + ("AA" if not enc.endswith("AA") else "BB")
    with pytest.raises(ValueError):
        decrypt_vault_payload(tampered, secret)


def test_api_token_auth_and_config_status() -> None:
    async def _run() -> None:
        cfg = _make_settings(api_token="secret-token-123", vault_secret="vault-key")
        transport = httpx.ASGITransport(app=create_app(seed=True, settings=cfg))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # Health luôn mở cho probe
            assert (await client.get("/api/health")).status_code == 200
            # Không có token → 401
            assert (await client.get("/api/documents")).status_code == 401
            assert (await client.get("/api/config/status")).status_code == 401

            # Có X-API-Key hợp lệ → 200 và không lộ secret
            ok = await client.get(
                "/api/config/status",
                headers={"x-api-key": "secret-token-123"},
            )
            assert ok.status_code == 200
            body = ok.json()
            assert body["api_token_required"] is True
            assert body["vault_encrypted"] is True
            assert "secret-token-123" not in json.dumps(body)
            assert "vault-key" not in json.dumps(body)

    asyncio.run(_run())


def test_seeded_queue_reconcile_approve_audit_and_exports() -> None:
    async def _run() -> None:
        cfg = _make_settings()
        transport = httpx.ASGITransport(app=create_app(seed=True, settings=cfg))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.get("/api/documents")
            assert res.status_code == 200
            assert len(res.json()) == 3

            mismatch = (await client.get("/api/documents/invoice-003")).json()
            assert mismatch["status"] == "needs_review"
            assert any(c["code"] == "total_mismatch" for c in mismatch["checks"])

            updated_fields = dict(mismatch["fields"])
            updated_fields["total"] = {"value": 16060000, "source_quote": "sửa tay"}
            patched = await client.patch(
                "/api/documents/invoice-003",
                json={"fields": updated_fields},
            )
            assert patched.status_code == 200
            assert not any(c["severity"] == "error" for c in patched.json()["checks"])

            approved = await client.post("/api/documents/invoice-003/approve")
            assert approved.status_code == 200
            assert approved.json()["status"] == "approved"

            # Xuất Word .docx hợp lệ (kiểm tra cấu trúc OOXML zip)
            docx_resp = await client.get("/api/documents/invoice-001/export/docx")
            assert docx_resp.status_code == 200
            with zipfile.ZipFile(io.BytesIO(docx_resp.content)) as zf:
                assert "word/document.xml" in zf.namelist()
                xml_body = zf.read("word/document.xml").decode("utf-8")
                assert "PHIẾU ĐỀ NGHỊ THANH TOÁN" in xml_body
                assert "Minh Phát" in xml_body

            # Xuất CSV UTF-8 BOM cho Excel
            csv_resp = await client.get("/api/documents/invoice-001/export/csv")
            assert csv_resp.status_code == 200
            assert csv_resp.content.startswith(b"\xef\xbb\xbf")
            assert "Giấy in A4" in csv_resp.content.decode("utf-8-sig")

            # Xuất JSON masked đảm bảo 0 byte PII thật
            masked_json = (
                await client.get("/api/documents/contract-001/export/json?masked=true")
            ).json()
            dumped = json.dumps(masked_json, ensure_ascii=False)
            assert "079088012345" not in dumped
            assert "[CCCD_1]" in dumped

            # Audit log ghi đủ chuỗi hành động trên invoice-003
            audits = (await client.get("/api/documents/invoice-003/audit")).json()
            actions = [a["action"] for a in audits]
            assert actions[:3] == ["ingested", "edited", "approved"]

    asyncio.run(_run())


def test_upload_real_pdf_and_encrypted_sqlite_persistence(tmp_path: Path) -> None:
    async def _run() -> None:
        db_file = tmp_path / "thuky.db"
        cfg = _make_settings(db_path=db_file, vault_secret="local-vault-encryption-secret")
        vf = VnFaker(2026)
        fonts = find_fonts()
        transport = httpx.ASGITransport(app=create_app(seed=False, settings=cfg))
        created_ids: list[str] = []

        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            for doc_type, builder in (("invoice", build_invoice), ("contract", build_contract)):
                truth, blocks = builder(vf, f"{doc_type}-001", 1)
                pdf_path = tmp_path / f"{truth.doc_id}.pdf"
                render_pdf(blocks, pdf_path, fonts, title=truth.doc_id)

                resp = await client.post(
                    "/api/documents/upload",
                    content=pdf_path.read_bytes(),
                    headers={"x-filename": pdf_path.name, "content-type": "application/pdf"},
                )
                assert resp.status_code == 200
                detail = resp.json()
                created_ids.append(detail["doc_id"])
                assert detail["doc_type"] == doc_type
                assert detail["has_file"] is True
                for span in truth.pii:
                    assert span.value not in detail["masked_text"]

                file_resp = await client.get(f"/api/documents/{detail['doc_id']}/file")
                assert file_resp.status_code == 200
                assert file_resp.content.startswith(b"%PDF")

        # Kiểm chứng trực tiếp file SQLite: vault_json, raw_text và fields_json đều mã hóa v1:
        with sqlite3.connect(str(db_file)) as conn:
            raw_vault = conn.execute("SELECT vault_json FROM pii_vault LIMIT 1").fetchone()[0]
            assert str(raw_vault).startswith("v1:")
            row_doc = conn.execute("SELECT raw_text, fields_json FROM documents LIMIT 1").fetchone()
            assert str(row_doc[0]).startswith("v1:")
            assert str(row_doc[1]).startswith("v1:")

        # Khởi tạo app mới trỏ cùng file SQLite — giải mã lại nguyên vẹn & xóa được
        reloaded = httpx.ASGITransport(app=create_app(seed=False, settings=cfg))
        async with httpx.AsyncClient(transport=reloaded, base_url="http://test") as client2:
            listed = (await client2.get("/api/documents")).json()
            assert {d["doc_id"] for d in listed} == set(created_ids)
            del_resp = await client2.delete(f"/api/documents/{created_ids[0]}")
            assert del_resp.status_code == 200
            assert del_resp.json()["deleted"] is True
            after = (await client2.get("/api/documents")).json()
            assert len(after) == len(created_ids) - 1

    asyncio.run(_run())


def test_mcp_server_protocol_and_pii_safety() -> None:
    mcp_dir = str(ROOT / "mcp")
    if mcp_dir not in sys.path:
        sys.path.insert(0, mcp_dir)
    import thuky_mcp  # type: ignore[import-not-found]

    init_resp = thuky_mcp.handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "thuky-mcp"

    tools_resp = thuky_mcp.handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tools_resp is not None
    names = {t["name"] for t in tools_resp["result"]["tools"]}
    assert {"thuky_mask_pii", "thuky_extract_safe", "thuky_reconcile_check"} <= names

    call_resp = thuky_mcp.handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "thuky_mask_pii",
                "arguments": {"text": "Đại diện: Ông Lê Quốc Hùng · Số CCCD: 079088012345"},
            },
        }
    )
    assert call_resp is not None
    assert call_resp["result"]["isError"] is False
    payload = json.loads(call_resp["result"]["content"][0]["text"])
    assert "079088012345" not in payload["masked_text"]
    assert "Lê Quốc Hùng" not in payload["masked_text"]
    assert payload["pii_count"] == 2


def test_security_hardening_uploads_edited_pii_sqlite_and_csv(tmp_path: Path) -> None:
    from thuky_api.webhook import send_approval_webhook

    # Webhook chỉ chấp nhận http/https
    bad_wh = send_approval_webhook("file:///etc/passwd", "sec", {"event": "test"})
    assert bad_wh.sent is False
    assert bad_wh.detail == "invalid_webhook_url"

    async def _run() -> None:
        db_file = tmp_path / "secure.db"
        cfg = _make_settings(
            db_path=db_file,
            vault_secret="hardened-secret-key-32bytes",
            api_token="tok-abc-999",
        )
        transport = httpx.ASGITransport(app=create_app(seed=True, settings=cfg))
        headers = {"x-api-key": "tok-abc-999"}
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Không nhận token qua query string (chống rò rỉ log/URL)
            q_resp = await client.get("/api/documents?token=tok-abc-999")
            assert q_resp.status_code == 401
            assert q_resp.headers.get("x-content-type-options") == "nosniff"
            assert q_resp.headers.get("referrer-policy") == "no-referrer"

            # 2. Chặn upload HTML/SVG (stored XSS) và PDF giả mạo magic bytes
            xss_resp = await client.post(
                "/api/documents/upload",
                content=b"<script>alert(1)</script>",
                headers={**headers, "x-filename": "evil.html", "content-type": "text/html"},
            )
            assert xss_resp.status_code == 415

            svg_resp = await client.post(
                "/api/documents/upload",
                content=b"<svg onload=alert(1)></svg>",
                headers={**headers, "x-filename": "icon.svg", "content-type": "image/svg+xml"},
            )
            assert svg_resp.status_code == 415

            fake_pdf = await client.post(
                "/api/documents/upload",
                content=b"not a real pdf",
                headers={**headers, "x-filename": "fake.pdf", "content-type": "application/pdf"},
            )
            assert fake_pdf.status_code == 422

            # 3. Path traversal filename được làm sạch & base64 lỗi trả 400
            bad_b64 = await client.post(
                "/api/documents/upload",
                json={"filename": "a.pdf", "content_base64": "!!!not-base64!!!"},
                headers=headers,
            )
            assert bad_b64.status_code == 400

            trav = await client.post(
                "/api/documents/upload",
                json={
                    "filename": "../../etc/079088012345_note.txt",
                    "raw_text": (
                        "HÓA ĐƠN GIÁ TRỊ GIA TĂNG\n"
                        "Đơn vị bán hàng: Công ty Test\n"
                        "STT Tên hàng hóa, dịch vụ ĐVT Số lượng Đơn giá Thành tiền\n"
                        "1 =CMD() Cái 1 100.000 100.000\n"
                        "Cộng tiền hàng: 100.000\n"
                        "Thuế suất GTGT: 10%    Tiền thuế GTGT: 10.000\n"
                        "Tổng tiền thanh toán: 110.000\n"
                    ),
                },
                headers=headers,
            )
            assert trav.status_code == 200
            trav_doc = trav.json()
            assert "/" not in trav_doc["filename"]
            assert ".." not in trav_doc["filename"]
            # Audit log không chứa CCCD thô nằm trong tên file
            audits_txt = json.dumps(trav_doc["audit_logs"], ensure_ascii=False)
            assert "079088012345" not in audits_txt

            # CSV export chặn formula injection
            csv_resp = await client.get(
                f"/api/documents/{trav_doc['doc_id']}/export/csv",
                headers=headers,
            )
            assert csv_resp.status_code == 200
            assert "'=CMD()" in csv_resp.content.decode("utf-8-sig")

            # 4. Sửa trường PII sang giá trị MỚI → vẫn phải bị che ở masked_fields & checks
            contract = (await client.get("/api/documents/contract-001", headers=headers)).json()
            edited_fields = json.loads(json.dumps(contract["fields"]))
            edited_fields["party_a"]["id_number"] = {
                "value": "07909988776",  # 11 số (sai định dạng CCCD + PII mới)
                "source_quote": "sửa tay",
            }
            patched = await client.patch(
                "/api/documents/contract-001",
                json={"fields": edited_fields},
                headers=headers,
            )
            assert patched.status_code == 200
            for ve in patched.json()["vault"]:
                assert not str(ve["value"]).startswith("[")
            masked_export = (
                await client.get(
                    "/api/documents/contract-001/export/json?masked=true",
                    headers=headers,
                )
            ).json()
            dumped_masked = json.dumps(masked_export, ensure_ascii=False)
            assert "07909988776" not in dumped_masked

        # 5. Toàn bộ raw_text, fields_json và pii_vault trong SQLite đều mã hóa v1:
        with sqlite3.connect(str(db_file)) as conn:
            row = conn.execute(
                "SELECT raw_text, fields_json FROM documents WHERE doc_id = 'contract-001'"
            ).fetchone()
            assert str(row[0]).startswith("v1:")
            assert str(row[1]).startswith("v1:")
            assert "079088012345" not in str(row[0])
            assert "07909988776" not in str(row[1])

    asyncio.run(_run())
