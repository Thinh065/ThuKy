"""Bộ đối soát số học & quy tắc pháp lý Việt Nam (inline reconciliation)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from thuky_api.schemas import DocType, ReconcileCheck

_MST_RE = re.compile(r"^\d{10}(?:-\d{3})?$")
_CCCD_RE = re.compile(r"^\d{12}$")


def unwrap(node: Any) -> Any:
    """Lấy giá trị gốc nếu trường được bọc dạng `{"value": ..., "source_quote": ...}`."""
    if isinstance(node, dict) and "value" in node and "source_quote" in node:
        return node["value"]
    return node


def _to_int(val: Any) -> int:
    raw = unwrap(val)
    if isinstance(raw, bool) or raw is None:
        return 0
    if isinstance(raw, (int, float)):
        return round(raw)
    digits = "".join(c for c in str(raw) if c.isdigit())
    return int(digits) if digits else 0


def _fmt_vn(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _to_date(val: Any) -> date | None:
    raw = unwrap(val)
    if not raw:
        return None
    text = str(raw).strip()
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def reconcile_invoice(fields: dict[str, Any]) -> list[ReconcileCheck]:
    checks: list[ReconcileCheck] = []
    items = fields.get("items") or []
    line_sum = 0
    item_errors = 0

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        qty = _to_int(item.get("quantity"))
        unit_price = _to_int(item.get("unit_price"))
        amount = _to_int(item.get("amount"))
        expected = qty * unit_price
        line_sum += amount
        if expected != amount:
            item_errors += 1
            checks.append(
                ReconcileCheck(
                    code="item_math_mismatch",
                    label=f"Dòng hàng #{idx + 1} lệch thành tiền",
                    severity="error",
                    detail=(
                        f"{qty} × {_fmt_vn(unit_price)} = "
                        f"{_fmt_vn(expected)} ≠ {_fmt_vn(amount)}"
                    ),
                    field_path=f"items.{idx}.amount",
                )
            )

    subtotal = _to_int(fields.get("subtotal"))
    vat_rate = _to_int(fields.get("vat_rate"))
    vat_amount = _to_int(fields.get("vat_amount"))
    total = _to_int(fields.get("total"))

    if items and line_sum != subtotal:
        checks.append(
            ReconcileCheck(
                code="subtotal_mismatch",
                label="Cộng tiền hàng không khớp bảng",
                severity="error",
                detail=(
                    f"Tổng bảng hàng {_fmt_vn(line_sum)} đ ≠ "
                    f"Cộng tiền hàng {_fmt_vn(subtotal)} đ"
                ),
                field_path="subtotal",
            )
        )

    expected_vat = round(subtotal * vat_rate / 100)
    if abs(expected_vat - vat_amount) > 1:
        checks.append(
            ReconcileCheck(
                code="vat_mismatch",
                label="Tiền thuế GTGT lệch thuế suất",
                severity="error",
                detail=(
                    f"{_fmt_vn(subtotal)} × {vat_rate}% = "
                    f"{_fmt_vn(expected_vat)} đ ≠ {_fmt_vn(vat_amount)} đ"
                ),
                field_path="vat_amount",
            )
        )

    if subtotal + vat_amount != total:
        checks.append(
            ReconcileCheck(
                code="total_mismatch",
                label="Tổng thanh toán lệch cộng tiền + VAT",
                severity="error",
                detail=(
                    f"{_fmt_vn(subtotal)} + {_fmt_vn(vat_amount)} = "
                    f"{_fmt_vn(subtotal + vat_amount)} đ ≠ {_fmt_vn(total)} đ"
                ),
                field_path="total",
            )
        )

    seller = fields.get("seller") or {}
    seller_mst = str(unwrap(seller.get("tax_code")) or "").strip()
    if seller_mst and not _MST_RE.match(seller_mst):
        checks.append(
            ReconcileCheck(
                code="invalid_mst",
                label="Mã số thuế bên bán sai định dạng",
                severity="warning",
                detail=f"Độ dài hiện tại {len(seller_mst)} ký tự (chuẩn 10 số hoặc 10-3 số).",
                field_path="seller.tax_code",
            )
        )

    if item_errors == 0 and not any(c.severity == "error" for c in checks):
        checks.append(
            ReconcileCheck(
                code="invoice_math_ok",
                label="Đối soát số học khớp 100%",
                severity="ok",
                detail=(
                    f"Cộng {_fmt_vn(subtotal)} + VAT {vat_rate}% "
                    f"({_fmt_vn(vat_amount)}) = {_fmt_vn(total)} đ"
                ),
            )
        )
    return checks


def reconcile_contract(fields: dict[str, Any]) -> list[ReconcileCheck]:
    checks: list[ReconcileCheck] = []
    penalty = _to_int(fields.get("penalty_rate"))
    if penalty > 8:
        checks.append(
            ReconcileCheck(
                code="penalty_over_legal_cap",
                label="Phạt vi phạm vượt trần Luật Thương mại",
                severity="error",
                detail=f"Mức phạt {penalty}% > 8% (Điều 301 Luật Thương mại 2005).",
                field_path="penalty_rate",
            )
        )
    else:
        checks.append(
            ReconcileCheck(
                code="penalty_ok",
                label=f"Mức phạt {penalty}% hợp lệ (≤ 8%)",
                severity="ok",
                detail="Phù hợp trần phạt vi phạm Điều 301 Luật Thương mại.",
                field_path="penalty_rate",
            )
        )

    start_d = _to_date(fields.get("start_date"))
    end_d = _to_date(fields.get("end_date"))
    sign_d = _to_date(fields.get("sign_date"))
    if start_d and end_d and end_d <= start_d:
        checks.append(
            ReconcileCheck(
                code="invalid_date_range",
                label="Ngày kết thúc phải sau ngày bắt đầu",
                severity="error",
                detail=f"{start_d.isoformat()} → {end_d.isoformat()}",
                field_path="end_date",
            )
        )
    if sign_d and start_d and start_d < sign_d:
        checks.append(
            ReconcileCheck(
                code="start_before_sign",
                label="Ngày thực hiện trước ngày ký",
                severity="warning",
                detail=f"Ký {sign_d.isoformat()}, bắt đầu {start_d.isoformat()}",
                field_path="start_date",
            )
        )

    for party_key, label in (("party_a", "Bên A"), ("party_b", "Bên B")):
        party = fields.get(party_key) or {}
        cccd = str(unwrap(party.get("id_number")) or "").strip()
        if cccd and not _CCCD_RE.match(cccd):
            checks.append(
                ReconcileCheck(
                    code=f"{party_key}_invalid_cccd",
                    label=f"Số CCCD {label} chưa đủ 12 số",
                    severity="warning",
                    detail=f"Độ dài hiện tại {len(cccd)} ký tự (cần đúng 12 chữ số).",
                    field_path=f"{party_key}.id_number",
                )
            )
        mst = str(unwrap(party.get("tax_code")) or "").strip()
        if mst and not _MST_RE.match(mst):
            checks.append(
                ReconcileCheck(
                    code=f"{party_key}_invalid_mst",
                    label=f"MST {label} sai định dạng",
                    severity="warning",
                    detail=f"Độ dài hiện tại {len(mst)} ký tự (chuẩn 10 số hoặc 10-3 số).",
                    field_path=f"{party_key}.tax_code",
                )
            )
    return checks


def reconcile(doc_type: DocType, fields: dict[str, Any]) -> list[ReconcileCheck]:
    if doc_type == "invoice":
        return reconcile_invoice(fields)
    return reconcile_contract(fields)


def extract_summary_meta(doc_type: DocType, fields: dict[str, Any]) -> tuple[str, int]:
    """Lấy (tên đối tác chính, tổng số tiền) để hiển thị trên hàng đợi duyệt."""
    if doc_type == "invoice":
        seller = fields.get("seller") or {}
        partner = str(
            unwrap(seller.get("company")) or unwrap(fields.get("buyer_name")) or "Chưa rõ"
        )
        return partner, _to_int(fields.get("total"))
    party_a = fields.get("party_a") or {}
    party_b = fields.get("party_b") or {}
    partner = str(unwrap(party_a.get("company")) or unwrap(party_b.get("company")) or "Chưa rõ")
    return partner, _to_int(fields.get("value"))
