"""FastAPI app của ThưKý — nạp PDF/scan, che PII cục bộ, trích xuất, duyệt & xuất Word/CSV."""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import unquote

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from thuky_api.config import Settings
from thuky_api.exporter import build_csv_bytes, build_docx_bytes
from thuky_api.ingest import ocr_available
from thuky_api.schemas import (
    AuditLogEntry,
    DocumentDetail,
    DocumentSummary,
    ExtractMode,
    PiiMaskRequest,
    PiiMaskResponse,
    SystemStatusResponse,
    UpdateDocumentRequest,
    UploadJsonRequest,
)
from thuky_api.store import DocumentStore, _mask_checks

_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MiB
_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ALLOWED_EXTS = (".pdf", ".txt", ".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff")
_BLOCKED_MIMES = ("text/html", "image/svg+xml", "application/javascript", "text/javascript")


def _sanitize_filename(raw: str) -> str:
    """Chặn path traversal (`../`) và ký tự điều khiển header trong tên tệp tải lên."""
    base = unquote(raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = "".join(ch for ch in base if ord(ch) >= 32 and ch not in ('"', "'", ";", "\x7f"))
    cleaned = cleaned.strip().lstrip(".")
    return (cleaned or "upload.pdf")[:180]


def _safe_download_stem(doc_id: str) -> str:
    stem = _SAFE_STEM_RE.sub("_", doc_id).strip("._")
    return stem or "document"


def _safe_content_type(filename: str, payload: bytes) -> str:
    """Suy ra Content-Type an toàn từ magic bytes / phần mở rộng, không tin header từ client."""
    lower = filename.lower()
    if payload.startswith(b"%PDF") or lower.endswith(".pdf"):
        return "application/pdf"
    if payload.startswith(b"\xff\xd8\xff") or lower.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if payload.startswith(b"\x89PNG\r\n\x1a\n") or lower.endswith(".png"):
        return "image/png"
    if (
        len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP"
    ) or lower.endswith(".webp"):
        return "image/webp"
    if payload.startswith((b"II*\x00", b"MM\x00*")) or lower.endswith((".tif", ".tiff")):
        return "image/tiff"
    return "text/plain; charset=utf-8"


def create_app(
    seed: bool = True,
    db_path: Path | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    cfg = settings or Settings.from_env(load_file=settings is None, db_path_override=db_path)

    app = FastAPI(
        title="ThưKý API",
        version="0.2.0",
        description="Trợ lý giấy tờ an toàn cho văn phòng Việt (PII Guard + Trích xuất + Đối soát)",
    )
    origins = list(cfg.cors_origins)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials="*" not in origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Filename"],
    )

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    store = DocumentStore(db_path=cfg.db_path, settings=cfg)
    if seed:
        store.seed_defaults()
    app.state.store = store
    app.state.settings = cfg

    def require_api_token(request: Request) -> None:
        if not cfg.api_token:
            return
        provided = request.headers.get("x-api-key", "").strip()
        if not provided:
            auth = request.headers.get("authorization", "")
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
        if not provided or not hmac.compare_digest(provided, cfg.api_token):
            raise HTTPException(status_code=401, detail="Thiếu hoặc sai THUKY_API_TOKEN.")

    auth_dep = [Depends(require_api_token)]

    @app.get("/api/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "documents": len(store.list_summaries()),
            "persistent": store.db_path is not None,
            "vault_encrypted": cfg.vault_encrypted,
        }

    @app.get("/api/config/status", response_model=SystemStatusResponse, dependencies=auth_dep)
    def config_status() -> SystemStatusResponse:
        storage_label = "SQLite cục bộ" if store.db_path is not None else "In-memory"
        if cfg.supabase_enabled:
            storage_label = f"{storage_label} + Supabase"
        return SystemStatusResponse(
            storage=storage_label,
            supabase_sync=cfg.supabase_enabled,
            vault_encrypted=cfg.vault_encrypted,
            api_token_required=bool(cfg.api_token),
            extractor_default="llm" if cfg.llm_enabled else "rule-local-v1",
            llm_model=cfg.llm_model or None,
            ocr_ready=ocr_available(),
            n8n_webhook_enabled=cfg.webhook_enabled,
            documents_count=len(store.list_summaries()),
        )

    @app.get("/api/documents", response_model=list[DocumentSummary], dependencies=auth_dep)
    def list_documents() -> list[DocumentSummary]:
        return store.list_summaries()

    @app.get("/api/documents/{doc_id}", response_model=DocumentDetail, dependencies=auth_dep)
    def get_document(doc_id: str, response: Response) -> DocumentDetail:
        doc = store.get(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        response.headers["Cache-Control"] = "no-store"
        return doc.to_detail()

    @app.get(
        "/api/documents/{doc_id}/audit",
        response_model=list[AuditLogEntry],
        dependencies=auth_dep,
    )
    def get_document_audit(doc_id: str) -> list[AuditLogEntry]:
        doc = store.get(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        return list(doc.audit_logs)

    @app.get("/api/documents/{doc_id}/file", dependencies=auth_dep)
    def get_document_file(doc_id: str) -> Response:
        doc = store.get(doc_id)
        if doc is None or doc.file_bytes is None:
            raise HTTPException(status_code=404, detail="Hồ sơ không có file gốc đính kèm.")
        safe_mime = _safe_content_type(doc.filename, doc.file_bytes)
        return Response(
            content=doc.file_bytes,
            media_type=safe_mime,
            headers={
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "sandbox",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/documents/{doc_id}/export/docx", dependencies=auth_dep)
    def export_docx(doc_id: str, masked: bool = False) -> Response:
        doc = store.get(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        payload = build_docx_bytes(
            doc.doc_type,
            doc.doc_id,
            doc.masked_fields if masked else doc.fields,
        )
        store.record_audit(doc_id, "exported_docx", f"Xuất Word (.docx) masked={masked}")
        suffix = "-masked" if masked else ""
        stem = _safe_download_stem(doc.doc_id)
        return Response(
            content=payload,
            media_type=_DOCX_MIME,
            headers={
                "Content-Disposition": f'attachment; filename="{stem}{suffix}.docx"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/documents/{doc_id}/export/csv", dependencies=auth_dep)
    def export_csv(doc_id: str, masked: bool = False) -> Response:
        doc = store.get(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        payload = build_csv_bytes(
            doc.doc_type,
            doc.doc_id,
            doc.masked_fields if masked else doc.fields,
        )
        store.record_audit(doc_id, "exported_csv", f"Xuất Excel (.csv) masked={masked}")
        suffix = "-masked" if masked else ""
        stem = _safe_download_stem(doc.doc_id)
        return Response(
            content=payload,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{stem}{suffix}.csv"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/documents/{doc_id}/export/json", dependencies=auth_dep)
    def export_json(doc_id: str, masked: bool = False) -> Response:
        doc = store.get(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        body = {
            "doc_id": doc.doc_id,
            "doc_type": doc.doc_type,
            "status": doc.status,
            "masked": masked,
            "fields": doc.masked_fields if masked else doc.fields,
            "checks": (
                _mask_checks(doc.checks, doc.vault)
                if masked
                else [c.model_dump() for c in doc.checks]
            ),
        }
        store.record_audit(doc_id, "exported_json", f"Xuất JSON masked={masked}")
        suffix = "-masked" if masked else ""
        stem = _safe_download_stem(doc.doc_id)
        return Response(
            content=json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8"),
            media_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{stem}{suffix}.json"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
            },
        )

    @app.post("/api/documents/upload", response_model=DocumentDetail, dependencies=auth_dep)
    async def upload_document(
        request: Request,
        mode: ExtractMode = "auto",
    ) -> DocumentDetail:
        content_type = request.headers.get("content-type", "application/octet-stream")
        raw_body = await request.body()
        if len(raw_body) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Kích thước tệp vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )

        if "application/json" in content_type.lower():
            try:
                parsed_json = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise HTTPException(status_code=400, detail="Payload JSON không hợp lệ.") from exc
            data = UploadJsonRequest.model_validate(parsed_json)
            safe_name = _sanitize_filename(data.filename)
            if data.raw_text:
                rec = store.create_from_text(safe_name, data.raw_text, mode=data.mode)
                return rec.to_detail()
            if data.content_base64:
                if not safe_name.lower().endswith(_ALLOWED_EXTS):
                    raise HTTPException(
                        status_code=415,
                        detail="Định dạng tệp base64 không được hỗ trợ.",
                    )
                try:
                    decoded = base64.b64decode(data.content_base64, validate=True)
                except (binascii.Error, ValueError) as exc:
                    raise HTTPException(
                        status_code=400,
                        detail="Chuỗi content_base64 không hợp lệ.",
                    ) from exc
                if len(decoded) > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Kích thước tệp sau giải mã vượt quá 20 MB.",
                    )
                try:
                    rec = store.create_from_bytes(
                        filename=safe_name,
                        payload=decoded,
                        content_type=_safe_content_type(safe_name, decoded),
                        mode=data.mode,
                    )
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                return rec.to_detail()
            raise HTTPException(
                status_code=400,
                detail="Cần truyền `raw_text` hoặc `content_base64`.",
            )

        if not raw_body:
            raise HTTPException(status_code=400, detail="Nội dung tải lên trống.")
        safe_name = _sanitize_filename(request.headers.get("x-filename", "upload.pdf"))
        lower_name = safe_name.lower()
        lower_ct = content_type.split(";")[0].strip().lower()
        if lower_ct in _BLOCKED_MIMES or not lower_name.endswith(_ALLOWED_EXTS):
            raise HTTPException(
                status_code=415,
                detail=(
                    "Định dạng tệp không được hỗ trợ "
                    "(chỉ nhận PDF, ảnh scan JPG/PNG/WEBP/TIFF hoặc TXT)."
                ),
            )
        if lower_name.endswith(".pdf") and not raw_body.startswith(b"%PDF"):
            raise HTTPException(
                status_code=422,
                detail="Tệp PDF không hợp lệ (sai chữ ký %PDF).",
            )
        safe_mime = _safe_content_type(safe_name, raw_body)
        try:
            rec = store.create_from_bytes(
                filename=safe_name,
                payload=raw_body,
                content_type=safe_mime,
                mode=mode,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return rec.to_detail()

    @app.patch("/api/documents/{doc_id}", response_model=DocumentDetail, dependencies=auth_dep)
    def patch_document(doc_id: str, body: UpdateDocumentRequest) -> DocumentDetail:
        doc = store.update_fields(doc_id, body.fields)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        return doc.to_detail()

    @app.post(
        "/api/documents/{doc_id}/approve",
        response_model=DocumentDetail,
        dependencies=auth_dep,
    )
    def approve_document(doc_id: str) -> DocumentDetail:
        doc = store.approve(doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        return doc.to_detail()

    @app.delete("/api/documents/{doc_id}", dependencies=auth_dep)
    def delete_document(doc_id: str) -> dict[str, object]:
        if not store.delete(doc_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ.")
        return {"deleted": True, "doc_id": doc_id}

    @app.post("/api/pii/mask", response_model=PiiMaskResponse, dependencies=auth_dep)
    def pii_mask(body: PiiMaskRequest) -> PiiMaskResponse:
        masked, entries = store.mask_preview(body.text)
        return PiiMaskResponse(masked_text=masked, vault=entries, count=len(entries))

    return app


app = create_app()
