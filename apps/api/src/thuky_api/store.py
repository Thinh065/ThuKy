"""Kho lưu trữ hồ sơ + PII Vault (mã hóa at-rest tùy chọn) + Audit Log + Supabase/n8n hooks."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pii_guard import PiiVault, mask_text
from pii_guard.types import PiiKind

from thuky_api.config import Settings
from thuky_api.crypto import decrypt_vault_payload, encrypt_vault_payload
from thuky_api.extract import extract_document
from thuky_api.ingest import ingest_bytes
from thuky_api.reconcile import extract_summary_meta, reconcile
from thuky_api.schemas import (
    AuditLogEntry,
    DocStatus,
    DocType,
    DocumentDetail,
    DocumentSummary,
    ExtractMode,
    ReconcileCheck,
    VaultEntrySchema,
)
from thuky_api.supabase_sync import SupabaseSync
from thuky_api.webhook import send_approval_webhook

_TOKEN_EXACT_RE = re.compile(r"^\[(?:TEN|CCCD|SDT|MST|STK|EMAIL|DIACHI)_\d+\]$")
_PII_FIELD_KINDS: dict[str, PiiKind] = {
    "tax_code": "MST",
    "id_number": "CCCD",
    "phone": "SDT",
    "email": "EMAIL",
    "bank_account": "STK",
    "address": "DIACHI",
    "representative": "TEN",
    "buyer_name": "TEN",
    "seller_signer": "TEN",
}

_SEED_INVOICE_OK = """HÓA ĐƠN GIÁ TRỊ GIA TĂNG
(Bản thể hiện của hóa đơn điện tử)
Ký hiệu: 1C26TMP    Số: 0000142
Ngày 14 tháng 04 năm 2026
Đơn vị bán hàng: Công ty TNHH Thương mại Dịch vụ Minh Phát
Mã số thuế: 0316482910
Địa chỉ: Số 128 Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh
Điện thoại: 0908 412 739    Email: ketoan@minhphat.vn
Số tài khoản: 19036482910018 tại Ngân hàng TMCP Kỹ thương Việt Nam (Techcombank)
Họ tên người mua hàng: Nguyễn Thị Thu Hà
Tên đơn vị: Công ty Cổ phần Công nghệ Sao Việt
Mã số thuế: 0108923415
Địa chỉ: Số 45 Lý Thường Kiệt, Phường Hoàn Kiếm, Thành phố Hà Nội
Hình thức thanh toán: TM/CK
STT Tên hàng hóa, dịch vụ ĐVT Số lượng Đơn giá Thành tiền
1 Giấy in A4 Double A 70gsm Ram 20 85.000 1.700.000
2 Mực in HP 107A Hộp 4 750.000 3.000.000
Cộng tiền hàng: 4.700.000
Thuế suất GTGT: 8%    Tiền thuế GTGT: 376.000
Tổng tiền thanh toán: 5.076.000
Số tiền viết bằng chữ: Năm triệu không trăm bảy mươi sáu nghìn đồng.
Người bán hàng (ký, ghi rõ họ tên): Trần Minh Quân
"""

_SEED_INVOICE_MISMATCH = """HÓA ĐƠN GIÁ TRỊ GIA TĂNG
(Bản thể hiện của hóa đơn điện tử)
Ký hiệu: 1C26TAK    Số: 0000891
Ngày 02 tháng 05 năm 2026
Đơn vị bán hàng: Công ty Cổ phần Nội thất An Khang
Mã số thuế: 0314009812-002
Địa chỉ: Số 214/8 Cách Mạng Tháng Tám, Phường Xuân Hòa, Thành phố Hồ Chí Minh
Điện thoại: +84 913 558 201    Email: sales@ankhang.vn
Số tài khoản: 0071009944123 tại Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank)
Họ tên người mua hàng: Phạm Hữu Phúc
Địa chỉ: Số 19 Điện Biên Phủ, Phường Gia Định, Thành phố Hồ Chí Minh
Hình thức thanh toán: CK
STT Tên hàng hóa, dịch vụ ĐVT Số lượng Đơn giá Thành tiền
1 Bàn làm việc gỗ MDF 1m2 Cái 4 2.200.000 8.800.000
2 Ghế xoay văn phòng lưng lưới Cái 4 1.450.000 5.800.000
Cộng tiền hàng: 14.600.000
Thuế suất GTGT: 10%    Tiền thuế GTGT: 1.460.000
Tổng tiền thanh toán: 15.800.000
Số tiền viết bằng chữ: Mười lăm triệu tám trăm nghìn đồng.
Người bán hàng (ký, ghi rõ họ tên): Đặng Ngọc Mai
"""

_SEED_CONTRACT = """CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
HỢP ĐỒNG MUA BÁN HÀNG HÓA
Số: 01/2026/HĐMB-HT
Hôm nay, ngày 20 tháng 03 năm 2026, tại Thành phố Hồ Chí Minh, chúng tôi gồm:
BÊN A (BÊN MUA): CÔNG TY CỔ PHẦN GIẢI PHÁP SỐ HƯNG THỊNH
Mã số thuế: 0312098765
Địa chỉ: Số 88 Hai Bà Trưng, Phường Sài Gòn, Thành phố Hồ Chí Minh
Đại diện: Ông Lê Quốc Hùng    Chức vụ: Giám đốc
Số CCCD: 079088012345
Điện thoại: 0913 224 881    Email: lienhe@hungthinh.vn
Số tài khoản: 0071001234567 tại Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank)
BÊN B (BÊN BÁN): CÔNG TY TNHH THIẾT BỊ VĂN PHÒNG ĐẠI NAM
Mã số thuế: 0105544332
Địa chỉ: Số 12 Tràng Tiền, Phường Hoàn Kiếm, Thành phố Hà Nội
Đại diện: Bà Phạm Ngọc Lan    Chức vụ: Tổng Giám đốc
Số CCCD: 001191009876
Điện thoại: 0987.651.204    Email: ketoan@dainam.vn
Số tài khoản: 12510000998877 tại Ngân hàng TMCP Đầu tư và Phát triển Việt Nam (BIDV)
Hai bên thống nhất ký kết hợp đồng với các điều khoản sau:
Điều 1. Nội dung hợp đồng
Bên B cung cấp cho Bên A: cung cấp và lắp đặt 15 bộ bàn ghế văn phòng.
Điều 2. Giá trị hợp đồng
Tổng giá trị hợp đồng là 120.000.000 đồng (Bằng chữ: Một trăm hai mươi triệu đồng),
đã bao gồm thuế GTGT.
Điều 3. Thời hạn thực hiện
Từ ngày 25/03/2026 đến ngày 23/06/2026.
Điều 4. Thanh toán
Bên A thanh toán bằng chuyển khoản trong vòng 15 ngày kể từ ngày nhận đủ hóa đơn và chứng từ hợp lệ.
Điều 5. Phạt vi phạm
Bên vi phạm nghĩa vụ chịu phạt 6% giá trị phần nghĩa vụ hợp đồng bị vi phạm.
Điều 6. Điều khoản chung
Hợp đồng được lập thành 02 bản có giá trị pháp lý như nhau, mỗi bên giữ 01 bản.
ĐẠI DIỆN BÊN A: Lê Quốc Hùng    ĐẠI DIỆN BÊN B: Phạm Ngọc Lan
"""

_SQLITE_DDL = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    status TEXT NOT NULL,
    extractor_used TEXT NOT NULL,
    is_scan INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    approved_at TEXT,
    raw_text TEXT NOT NULL,
    masked_text TEXT NOT NULL,
    fields_json TEXT NOT NULL,
    masked_fields_json TEXT NOT NULL,
    checks_json TEXT NOT NULL,
    content_type TEXT NOT NULL,
    file_bytes BLOB
);
CREATE TABLE IF NOT EXISTS pii_vault (
    doc_id TEXT PRIMARY KEY,
    vault_json TEXT NOT NULL,
    FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class StoredDoc:
    doc_id: str
    filename: str
    doc_type: DocType
    status: DocStatus
    extractor_used: str
    is_scan: bool
    created_at: str
    raw_text: str
    masked_text: str
    fields: dict[str, Any]
    masked_fields: dict[str, Any]
    vault: PiiVault
    checks: list[ReconcileCheck]
    audit_logs: list[AuditLogEntry] = field(default_factory=list)
    approved_at: str | None = None
    file_bytes: bytes | None = None
    content_type: str = "application/pdf"

    def vault_entries(self) -> list[VaultEntrySchema]:
        return [
            VaultEntrySchema(token=tok, kind=self.vault.token_to_kind[tok], value=val)
            for tok, val in self.vault.token_to_value.items()
        ]

    def to_summary(self) -> DocumentSummary:
        partner, total = extract_summary_meta(self.doc_type, self.fields)
        return DocumentSummary(
            doc_id=self.doc_id,
            filename=self.filename,
            doc_type=self.doc_type,
            partner=partner,
            total_amount=total,
            status=self.status,
            pii_count=len(self.vault),
            error_count=sum(1 for c in self.checks if c.severity == "error"),
            warning_count=sum(1 for c in self.checks if c.severity == "warning"),
            extractor_used=self.extractor_used,
            is_scan=self.is_scan,
            created_at=self.created_at,
        )

    def to_detail(self) -> DocumentDetail:
        partner, total = extract_summary_meta(self.doc_type, self.fields)
        return DocumentDetail(
            doc_id=self.doc_id,
            filename=self.filename,
            doc_type=self.doc_type,
            partner=partner,
            total_amount=total,
            status=self.status,
            extractor_used=self.extractor_used,
            is_scan=self.is_scan,
            has_file=self.file_bytes is not None,
            created_at=self.created_at,
            approved_at=self.approved_at,
            raw_text=self.raw_text,
            masked_text=self.masked_text,
            fields=self.fields,
            masked_fields=self.masked_fields,
            vault=self.vault_entries(),
            checks=self.checks,
            audit_logs=list(self.audit_logs),
        )


_LONG_DIGITS_RE = re.compile(r"(?<!\d)\d{9,16}(?!\d)")


def _replace_known_vault(text: str, vault: PiiVault) -> str:
    """Thay thế mọi giá trị đã đăng ký trong vault (ưu tiên chuỗi dài trước) và quét PII mới."""
    out = text
    pairs = sorted(vault.token_to_value.items(), key=lambda kv: len(kv[1]), reverse=True)
    for token, val in pairs:
        if val and val in out:
            out = out.replace(val, token)
    # Quét thêm PII mới nhưng tuyệt đối không đăng ký lại token `[KIND_n]` làm giá trị vault.
    probe = mask_text(out)
    for match in probe.matches:
        val_clean = match.value.strip()
        if not val_clean or _TOKEN_EXACT_RE.match(val_clean):
            continue
        if re.search(r"\[(?:TEN|CCCD|SDT|MST|STK|EMAIL|DIACHI)_\d+\]", val_clean):
            continue
        tok = vault.register(match.kind, val_clean)
        out = out.replace(match.value, tok)
    return out


def _mask_filename(filename: str, vault: PiiVault) -> str:
    """Che chuỗi số dài (CCCD/MST/SĐT/STK) và PII trong tên tệp trước khi ghi audit/webhook."""
    spaced = filename.replace("_", " ").replace("-", " ")
    masked = _replace_known_vault(spaced, vault)
    return _LONG_DIGITS_RE.sub("[ID_MASKED]", masked)


def _mask_checks(checks: list[ReconcileCheck], vault: PiiVault) -> list[dict[str, Any]]:
    masked: list[dict[str, Any]] = []
    for c in checks:
        dumped = c.model_dump()
        dumped["label"] = _replace_known_vault(str(dumped.get("label", "")), vault)
        dumped["detail"] = _replace_known_vault(str(dumped.get("detail", "")), vault)
        masked.append(dumped)
    return masked


def _remask_fields(obj: Any, vault: PiiVault, field_key: str | None = None) -> Any:
    """Ánh xạ ngược cả PII cũ lẫn PII mới người dùng vừa sửa trên UI thành token `[KIND_N]`."""
    if isinstance(obj, str):
        clean = obj.strip()
        if not clean or _TOKEN_EXACT_RE.match(clean):
            return obj
        if field_key in _PII_FIELD_KINDS:
            return vault.register(_PII_FIELD_KINDS[field_key], clean)
        return _replace_known_vault(obj, vault)
    if isinstance(obj, list):
        return [_remask_fields(item, vault) for item in obj]
    if isinstance(obj, dict):
        if "value" in obj and "source_quote" in obj and field_key in _PII_FIELD_KINDS:
            masked_leaf: dict[str, Any] = {}
            for k, v in obj.items():
                if k == "value":
                    masked_leaf[k] = _remask_fields(v, vault, field_key=field_key)
                elif k == "source_quote" and isinstance(v, str):
                    masked_leaf[k] = _replace_known_vault(v, vault)
                else:
                    masked_leaf[k] = _remask_fields(v, vault)
            return masked_leaf
        return {k: _remask_fields(v, vault, field_key=k) for k, v in obj.items()}
    return obj


@dataclass
class DocumentStore:
    db_path: Path | None = None
    settings: Settings | None = None
    _items: dict[str, StoredDoc] = field(default_factory=dict)
    _supabase: SupabaseSync | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.settings is None:
            self.settings = Settings.from_env(load_file=False, db_path_override=self.db_path)
        elif self.db_path is None:
            self.db_path = self.settings.db_path
        self._supabase = SupabaseSync(self.settings)
        if self.db_path is not None:
            self._init_sqlite()
            self._load_all_from_sqlite()

    @property
    def _vault_secret(self) -> str:
        return self.settings.vault_secret if self.settings else ""

    def _connect(self) -> sqlite3.Connection:
        assert self.db_path is not None
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_sqlite(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SQLITE_DDL)

    def _load_all_from_sqlite(self) -> None:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT d.*, v.vault_json FROM documents d "
                "LEFT JOIN pii_vault v ON d.doc_id = v.doc_id "
                "ORDER BY d.created_at ASC"
            ).fetchall()
            audit_rows = conn.execute(
                "SELECT doc_id, timestamp, action, detail FROM audit_logs ORDER BY id ASC"
            ).fetchall()

        audits_by_doc: dict[str, list[AuditLogEntry]] = {}
        for a in audit_rows:
            audits_by_doc.setdefault(str(a["doc_id"]), []).append(
                AuditLogEntry(
                    timestamp=str(a["timestamp"]),
                    action=str(a["action"]),
                    detail=str(a["detail"]),
                )
            )

        for row in rows:
            vault_raw: dict[str, Any] = {}
            if row["vault_json"]:
                plain = decrypt_vault_payload(str(row["vault_json"]), self._vault_secret)
                vault_raw = json.loads(plain)
            raw_text = decrypt_vault_payload(str(row["raw_text"]), self._vault_secret)
            fields_plain = decrypt_vault_payload(str(row["fields_json"]), self._vault_secret)
            checks_raw = json.loads(row["checks_json"])
            doc_type: DocType = "contract" if row["doc_type"] == "contract" else "invoice"
            status_raw = str(row["status"])
            status: DocStatus = (
                "approved"
                if status_raw == "approved"
                else "needs_review"
                if status_raw == "needs_review"
                else "pending"
            )
            self._items[row["doc_id"]] = StoredDoc(
                doc_id=row["doc_id"],
                filename=row["filename"],
                doc_type=doc_type,
                status=status,
                extractor_used=row["extractor_used"],
                is_scan=bool(row["is_scan"]),
                created_at=row["created_at"],
                approved_at=row["approved_at"],
                raw_text=raw_text,
                masked_text=row["masked_text"],
                fields=json.loads(fields_plain),
                masked_fields=json.loads(row["masked_fields_json"]),
                vault=PiiVault.from_dict(vault_raw),
                checks=[ReconcileCheck.model_validate(c) for c in checks_raw],
                audit_logs=audits_by_doc.get(str(row["doc_id"]), []),
                file_bytes=bytes(row["file_bytes"]) if row["file_bytes"] is not None else None,
                content_type=row["content_type"],
            )

    def _persist(self, doc: StoredDoc) -> None:
        if self.db_path is not None:
            vault_plain = json.dumps(doc.vault.to_dict(), ensure_ascii=False)
            vault_stored = encrypt_vault_payload(vault_plain, self._vault_secret)
            raw_text_stored = encrypt_vault_payload(doc.raw_text, self._vault_secret)
            fields_stored = encrypt_vault_payload(
                json.dumps(doc.fields, ensure_ascii=False),
                self._vault_secret,
            )
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO documents (
                        doc_id, filename, doc_type, status, extractor_used, is_scan,
                        created_at, approved_at, raw_text, masked_text, fields_json,
                        masked_fields_json, checks_json, content_type, file_bytes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(doc_id) DO UPDATE SET
                        status=excluded.status,
                        approved_at=excluded.approved_at,
                        fields_json=excluded.fields_json,
                        masked_fields_json=excluded.masked_fields_json,
                        checks_json=excluded.checks_json
                    """,
                    (
                        doc.doc_id,
                        doc.filename,
                        doc.doc_type,
                        doc.status,
                        doc.extractor_used,
                        int(doc.is_scan),
                        doc.created_at,
                        doc.approved_at,
                        raw_text_stored,
                        doc.masked_text,
                        fields_stored,
                        json.dumps(doc.masked_fields, ensure_ascii=False),
                        json.dumps([c.model_dump() for c in doc.checks], ensure_ascii=False),
                        doc.content_type,
                        doc.file_bytes,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO pii_vault (doc_id, vault_json) VALUES (?, ?)
                    ON CONFLICT(doc_id) DO UPDATE SET vault_json=excluded.vault_json
                    """,
                    (doc.doc_id, vault_stored),
                )

        if self._supabase and self._supabase.enabled:
            # Dùng masked_fields để đảm bảo partner_name không rơi vào buyer_name (PII)
            masked_partner, total = extract_summary_meta(doc.doc_type, doc.masked_fields)
            safe_filename = _mask_filename(doc.filename, doc.vault)
            v_entries = [
                (tok, doc.vault.token_to_kind[tok], val)
                for tok, val in doc.vault.token_to_value.items()
            ]
            self._supabase.sync_document(
                doc_id=doc.doc_id,
                filename=safe_filename,
                doc_type=doc.doc_type,
                status=doc.status,
                is_scan=doc.is_scan,
                partner_name=masked_partner,
                total_amount=total,
                extractor_used=doc.extractor_used,
                masked_text=doc.masked_text,
                masked_fields=doc.masked_fields,
                checks=_mask_checks(doc.checks, doc.vault),
                vault_entries=v_entries,
                approved_at=doc.approved_at,
            )

    def record_audit(self, doc_id: str, action: str, detail: str) -> None:
        safe_detail = mask_text(detail).masked_text
        entry = AuditLogEntry(timestamp=_now_iso(), action=action, detail=safe_detail)
        doc = self._items.get(doc_id)
        if doc is not None:
            doc.audit_logs.append(entry)
        if self.db_path is not None:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO audit_logs (doc_id, timestamp, action, detail) "
                    "VALUES (?, ?, ?, ?)",
                    (doc_id, entry.timestamp, entry.action, entry.detail),
                )
        if self._supabase and self._supabase.enabled:
            self._supabase.log_audit(doc_id, action, {"detail": safe_detail})

    def seed_defaults(self) -> None:
        if self._items:
            return
        self.create_from_text("invoice-001.pdf", _SEED_INVOICE_OK, doc_id="invoice-001")
        self.create_from_text(
            "invoice-003_scan.pdf",
            _SEED_INVOICE_MISMATCH,
            doc_id="invoice-003",
            is_scan=True,
        )
        self.create_from_text("contract-001.pdf", _SEED_CONTRACT, doc_id="contract-001")

    def list_summaries(self) -> list[DocumentSummary]:
        return [doc.to_summary() for doc in self._items.values()]

    def get(self, doc_id: str) -> StoredDoc | None:
        return self._items.get(doc_id)

    def create_from_text(
        self,
        filename: str,
        raw_text: str,
        mode: ExtractMode = "auto",
        doc_id: str | None = None,
        is_scan: bool = False,
        file_bytes: bytes | None = None,
        content_type: str = "application/pdf",
    ) -> StoredDoc:
        outcome = extract_document(raw_text, mode=mode)
        has_err = any(c.severity == "error" for c in outcome.checks)
        status: DocStatus = "needs_review" if has_err else "pending"
        assigned_id = doc_id or f"{outcome.doc_type}-{uuid.uuid4().hex[:6]}"
        record = StoredDoc(
            doc_id=assigned_id,
            filename=filename,
            doc_type=outcome.doc_type,
            status=status,
            extractor_used=outcome.extractor_used,
            is_scan=is_scan,
            created_at=_now_iso(),
            raw_text=raw_text,
            masked_text=outcome.mask_result.masked_text,
            fields=outcome.fields,
            masked_fields=outcome.masked_fields,
            vault=outcome.mask_result.vault,
            checks=outcome.checks,
            file_bytes=file_bytes,
            content_type=content_type,
        )
        self._items[assigned_id] = record
        self._persist(record)
        safe_filename = _mask_filename(filename, record.vault)
        self.record_audit(
            assigned_id,
            "ingested",
            f"Nạp {safe_filename} ({'OCR' if is_scan else 'text'}) · che {len(record.vault)} PII · "
            f"{record.extractor_used}",
        )
        return record

    def create_from_bytes(
        self,
        filename: str,
        payload: bytes,
        content_type: str = "application/pdf",
        mode: ExtractMode = "auto",
    ) -> StoredDoc:
        ingested = ingest_bytes(filename, payload)
        return self.create_from_text(
            filename=filename,
            raw_text=ingested.text,
            mode=mode,
            is_scan=ingested.is_scan,
            file_bytes=payload,
            content_type=content_type,
        )

    def update_fields(self, doc_id: str, new_fields: dict[str, Any]) -> StoredDoc | None:
        doc = self._items.get(doc_id)
        if doc is None:
            return None
        doc.fields = new_fields
        doc.masked_fields = _remask_fields(new_fields, doc.vault)
        doc.checks = reconcile(doc.doc_type, new_fields)
        if doc.status != "approved":
            has_err = any(c.severity == "error" for c in doc.checks)
            doc.status = "needs_review" if has_err else "pending"
        self._persist(doc)
        err_cnt = sum(1 for c in doc.checks if c.severity == "error")
        self.record_audit(doc_id, "edited", f"Cập nhật trường trích xuất · lỗi đối soát={err_cnt}")
        return doc

    def approve(self, doc_id: str) -> StoredDoc | None:
        doc = self._items.get(doc_id)
        if doc is None:
            return None
        doc.status = "approved"
        doc.approved_at = _now_iso()
        self._persist(doc)
        self.record_audit(doc_id, "approved", "Đã duyệt chốt hồ sơ")

        if self.settings and self.settings.webhook_enabled:
            # Tuyệt đối dùng masked_fields để không lọt buyer_name (PII) ra webhook n8n
            masked_partner, total = extract_summary_meta(doc.doc_type, doc.masked_fields)
            safe_filename = _mask_filename(doc.filename, doc.vault)
            wh = send_approval_webhook(
                self.settings.n8n_approve_webhook_url,
                self.settings.n8n_webhook_secret,
                {
                    "event": "document.approved",
                    "doc_id": doc.doc_id,
                    "doc_type": doc.doc_type,
                    "filename": safe_filename,
                    "partner": masked_partner,
                    "total_amount": total,
                    "approved_at": doc.approved_at,
                    "masked_fields": doc.masked_fields,
                    "checks": _mask_checks(doc.checks, doc.vault),
                },
            )
            self.record_audit(
                doc_id,
                "webhook_sent" if wh.sent else "webhook_failed",
                f"n8n webhook: {wh.detail}",
            )
        return doc

    def delete(self, doc_id: str) -> bool:
        if doc_id not in self._items:
            return False
        del self._items[doc_id]
        if self.db_path is not None:
            with self._connect() as conn:
                conn.execute("DELETE FROM audit_logs WHERE doc_id = ?", (doc_id,))
                conn.execute("DELETE FROM pii_vault WHERE doc_id = ?", (doc_id,))
                conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        return True

    def mask_preview(self, text: str) -> tuple[str, list[VaultEntrySchema]]:
        res = mask_text(text)
        entries = [
            VaultEntrySchema(token=tok, kind=res.vault.token_to_kind[tok], value=val)
            for tok, val in res.vault.token_to_value.items()
        ]
        return res.masked_text, entries
