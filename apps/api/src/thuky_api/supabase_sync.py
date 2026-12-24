"""Bộ đồng bộ tùy chọn sang Supabase Postgres qua PostgREST (chỉ chạy khi cấu hình `.env`).

Khớp trực tiếp với schema `supabase/migrations/0001_init.sql`:
  - `documents`: chỉ lưu `masked_text` + metadata.
  - `extractions`: chỉ lưu `masked_fields` + `reconcile_checks`.
  - `pii_vault`: lưu từng token `[KIND_n]` kèm `ciphertext` đã mã hóa.
  - `audit_logs`: ghi lịch sử thao tác không chứa PII thô.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

import httpx

from thuky_api.config import Settings
from thuky_api.crypto import encrypt_vault_payload


def _doc_uuid(doc_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"thuky:doc:{doc_id}"))


class SupabaseSync:
    def __init__(self, settings: Settings) -> None:
        self.url = settings.supabase_url
        self.key = settings.supabase_service_key
        self.owner_id = settings.supabase_owner_id
        self.vault_secret = settings.vault_secret

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.key and self.owner_id)

    def _headers(
        self,
        prefer: str = "resolution=merge-duplicates,return=minimal",
    ) -> dict[str, str]:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": prefer,
        }

    def sync_document(
        self,
        *,
        doc_id: str,
        filename: str,
        doc_type: str,
        status: str,
        is_scan: bool,
        partner_name: str,
        total_amount: int,
        extractor_used: str,
        masked_text: str,
        masked_fields: dict[str, Any],
        checks: list[dict[str, Any]],
        vault_entries: Sequence[tuple[str, str, str]],
        approved_at: str | None,
    ) -> tuple[bool, str]:
        if not self.enabled:
            return False, "disabled"
        row_id = _doc_uuid(doc_id)
        try:
            with httpx.Client(timeout=10.0) as client:
                r1 = client.post(
                    f"{self.url}/rest/v1/documents",
                    headers=self._headers(),
                    json={
                        "id": row_id,
                        "owner_id": self.owner_id,
                        "filename": filename,
                        "doc_type": doc_type,
                        "status": status,
                        "is_scan": is_scan,
                        "partner_name": partner_name,
                        "total_amount": total_amount,
                        "extractor_used": extractor_used,
                        "masked_text": masked_text,
                        "approved_at": approved_at,
                    },
                )
                r1.raise_for_status()

                r2 = client.post(
                    f"{self.url}/rest/v1/extractions",
                    headers=self._headers("return=minimal"),
                    json={
                        "document_id": row_id,
                        "masked_fields": masked_fields,
                        "reconcile_checks": checks,
                    },
                )
                r2.raise_for_status()

                if vault_entries:
                    rows = []
                    for token, kind, value in vault_entries:
                        enc = encrypt_vault_payload(value, self.vault_secret).encode("utf-8")
                        rows.append(
                            {
                                "document_id": row_id,
                                "owner_id": self.owner_id,
                                "token": token,
                                "kind": kind,
                                "ciphertext": "\\x" + enc.hex(),
                            }
                        )
                    r3 = client.post(
                        f"{self.url}/rest/v1/pii_vault?on_conflict=document_id,token",
                        headers=self._headers(),
                        json=rows,
                    )
                    r3.raise_for_status()
            return True, "synced"
        except Exception as exc:
            return False, str(exc)

    def log_audit(self, doc_id: str, action: str, meta: dict[str, Any]) -> None:
        if not self.enabled:
            return
        try:
            httpx.post(
                f"{self.url}/rest/v1/audit_logs",
                headers=self._headers("return=minimal"),
                json={
                    "document_id": _doc_uuid(doc_id),
                    "actor_id": self.owner_id,
                    "action": action,
                    "meta": meta,
                },
                timeout=6.0,
            )
        except Exception:
            return
