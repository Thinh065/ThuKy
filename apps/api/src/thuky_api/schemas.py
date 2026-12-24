"""Schema API cho ThưKý — khớp trực tiếp với `eval/thuky_eval/schemas.py`."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DocType = Literal["invoice", "contract"]
DocStatus = Literal["pending", "needs_review", "approved"]
ExtractMode = Literal["auto", "rule", "llm"]
CheckSeverity = Literal["ok", "warning", "error"]


class ReconcileCheck(BaseModel):
    code: str
    label: str
    severity: CheckSeverity
    detail: str
    field_path: str | None = None


class VaultEntrySchema(BaseModel):
    token: str
    kind: str
    value: str


class AuditLogEntry(BaseModel):
    timestamp: str
    action: str
    detail: str


class SystemStatusResponse(BaseModel):
    storage: str
    supabase_sync: bool
    vault_encrypted: bool
    api_token_required: bool
    extractor_default: str
    llm_model: str | None = None
    ocr_ready: bool
    n8n_webhook_enabled: bool
    documents_count: int


class DocumentSummary(BaseModel):
    doc_id: str
    filename: str
    doc_type: DocType
    partner: str
    total_amount: int
    status: DocStatus
    pii_count: int
    error_count: int
    warning_count: int
    extractor_used: str
    is_scan: bool = False
    created_at: str


class DocumentDetail(BaseModel):
    doc_id: str
    filename: str
    doc_type: DocType
    partner: str
    total_amount: int
    status: DocStatus
    extractor_used: str
    is_scan: bool = False
    has_file: bool = False
    created_at: str
    approved_at: str | None = None
    raw_text: str
    masked_text: str
    fields: dict[str, Any]
    masked_fields: dict[str, Any]
    vault: list[VaultEntrySchema]
    checks: list[ReconcileCheck]
    audit_logs: list[AuditLogEntry] = Field(default_factory=list)


class UploadJsonRequest(BaseModel):
    filename: str = Field(default="document.txt")
    raw_text: str | None = None
    content_base64: str | None = None
    mode: ExtractMode = "auto"


class UpdateDocumentRequest(BaseModel):
    fields: dict[str, Any]


class PiiMaskRequest(BaseModel):
    text: str


class PiiMaskResponse(BaseModel):
    masked_text: str
    vault: list[VaultEntrySchema]
    count: int
