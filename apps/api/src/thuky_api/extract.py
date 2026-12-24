"""Pipeline trích xuất an toàn PII cho ThưKý (hỗ trợ cả PDF sạch lẫn văn bản OCR bị nhiễu dấu).

Mọi văn bản bắt buộc đi qua `pii_guard.mask_text()` TRƯỚC khi vào bộ trích xuất
(kể cả `rule` baseline cục bộ lẫn `llm` OpenAI-compatible: Ollama / 9Router / Cloud),
rồi mới khôi phục giá trị thật cục bộ bằng `pii_guard.unmask_data()`.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx
from pii_guard import MaskResult, mask_text, unmask_data

from thuky_api.reconcile import reconcile
from thuky_api.schemas import DocType, ExtractMode, ReconcileCheck

_DATE_WORDS_RE = re.compile(
    r"ngay\s+(\d{1,2})\s+thang\s+(\d{1,2})\s+n[a-z]*m\s+(\d{4})",
    re.IGNORECASE,
)
_DATE_DMY_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_ITEM_ROW_RE = re.compile(
    r"^(\d+)\s+(.+?)\s+(\S+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)$"
)


@dataclass(frozen=True)
class ExtractionOutcome:
    doc_type: DocType
    extractor_used: str
    mask_result: MaskResult
    masked_fields: dict[str, Any]
    fields: dict[str, Any]
    checks: list[ReconcileCheck]


def _fold(text: str) -> str:
    """Bỏ dấu tiếng Việt / ký tự OCR nhiễu để khớp nhãn ổn định trên cả PDF và ảnh scan."""
    s = text.replace("Đ", "D").replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", s)
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip().lower()


def _leaf(value: Any, quote: str) -> dict[str, Any]:
    return {"value": value, "source_quote": quote.strip()}


def _parse_vnd(raw: str) -> int:
    digits = "".join(c for c in raw if c.isdigit())
    return int(digits) if digits else 0


def _parse_vn_date(text: str) -> str | None:
    m = _DATE_WORDS_RE.search(_fold(text))
    if m:
        d, mo, y = (int(g) for g in m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"
    m = _DATE_DMY_RE.search(text)
    if m:
        d, mo, y = (int(g) for g in m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"
    return None


def classify_doc_type(masked_text: str) -> DocType:
    folded = _fold(masked_text)
    if "hop dong" in folded or "ben a (" in folded or "ben a(" in folded:
        return "contract"
    return "invoice"


def _join_wrapped_lines(lines: list[str], start_idx: int, stop_prefixes: tuple[str, ...]) -> str:
    parts = [lines[start_idx].strip()]
    idx = start_idx + 1
    while idx < len(lines):
        nxt = lines[idx].strip()
        fnxt = _fold(nxt)
        if not nxt or any(fnxt.startswith(p) for p in stop_prefixes):
            break
        parts.append(nxt)
        idx += 1
    return " ".join(parts)


def _extract_invoice_rules(masked_text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in masked_text.splitlines() if ln.strip()]

    series_val, number_val, series_quote = "", "", ""
    issue_date_val, issue_date_quote = "", ""
    seller_company, seller_company_q = "", ""
    seller_mst, seller_mst_q = None, ""
    seller_addr, seller_addr_q = "", ""
    seller_phone, seller_phone_q = None, ""
    seller_email, seller_email_q = None, ""
    seller_stk, seller_bank, seller_bank_q = None, None, ""

    buyer_name, buyer_name_q = "", ""
    buyer_company, buyer_company_q = None, ""
    buyer_mst, buyer_mst_q = None, ""
    buyer_addr, buyer_addr_q = "", ""
    payment_method, payment_method_q = "", ""

    subtotal, subtotal_q = 0, ""
    vat_rate, vat_amount, vat_q = 0, 0, ""
    total, total_q = 0, ""
    total_words, total_words_q = "", ""
    seller_signer, seller_signer_q = "", ""
    items: list[dict[str, Any]] = []

    section = "header"
    in_table = False

    for i, line in enumerate(lines):
        fl = _fold(line)

        if fl.startswith("ky hi") and ":" in line:
            m = re.search(r":\s*(\S+)\s+\S+:\s*(\S+)", line)
            if m:
                series_val, number_val, series_quote = m.group(1), m.group(2), line
            continue

        if not issue_date_val and _DATE_WORDS_RE.search(fl):
            parsed = _parse_vn_date(line)
            if parsed:
                issue_date_val, issue_date_quote = parsed, line
            continue

        if fl.startswith("don vi ban hang:") or (fl.startswith("don vi ban") and ":" in line):
            section = "seller"
            seller_company = line.split(":", 1)[1].strip()
            seller_company_q = line
            continue

        if (fl.startswith("ho ten ngu") or fl.startswith("ho ten")) and ":" in line:
            section = "buyer"
            buyer_name = line.split(":", 1)[1].strip()
            buyer_name_q = line
            continue

        if fl.startswith("ten don vi") and ":" in line:
            buyer_company = line.split(":", 1)[1].strip()
            buyer_company_q = line
            continue

        if (fl.startswith("ma so thu") or fl.startswith("mst")) and ":" in line:
            val = line.split(":", 1)[1].strip()
            if section == "seller":
                seller_mst, seller_mst_q = val, line
            else:
                buyer_mst, buyer_mst_q = val, line
            continue

        if fl.startswith("dia chi") and ":" in line:
            val = line.split(":", 1)[1].strip()
            if section == "seller":
                seller_addr, seller_addr_q = val, line
            else:
                buyer_addr, buyer_addr_q = val, line
            continue

        if (fl.startswith("dien thoai") or fl.startswith("din thoai")) and ":" in line:
            m = re.search(
                r":\s*(.+?)(?:\s+Email:\s*(\S+))?$",
                line,
                re.IGNORECASE,
            )
            if m and section == "seller":
                seller_phone = m.group(1).strip()
                seller_phone_q = line
                if m.group(2):
                    seller_email = m.group(2).strip()
                    seller_email_q = line
            continue

        if fl.startswith("so tai kho") and ":" in line:
            m = re.search(r":\s*(\S+)\s+tai\s+(.+)$", line, re.IGNORECASE)
            if not m:
                m = re.search(r":\s*(\S+)\s+\S+\s+(.+)$", line)
            if m and section == "seller":
                seller_stk = m.group(1).strip()
                seller_bank = m.group(2).strip()
                seller_bank_q = line
            continue

        if fl.startswith("hinh thuc thanh toan") and ":" in line:
            payment_method = line.split(":", 1)[1].strip()
            payment_method_q = line
            continue

        if fl.startswith("stt ") and ("thanh tien" in fl or "don gia" in fl):
            in_table = True
            continue

        if (fl.startswith("cong tien hang") or fl.startswith("cng tien hang")) and ":" in line:
            in_table = False
            subtotal = _parse_vnd(line.split(":", 1)[1])
            subtotal_q = line
            continue

        if in_table:
            rm = _ITEM_ROW_RE.match(line)
            if rm:
                items.append(
                    {
                        "description": _leaf(rm.group(2).strip(), line),
                        "unit": _leaf(rm.group(3).strip(), line),
                        "quantity": _leaf(int(rm.group(4)), line),
                        "unit_price": _leaf(_parse_vnd(rm.group(5)), line),
                        "amount": _leaf(_parse_vnd(rm.group(6)), line),
                    }
                )
            continue

        if fl.startswith("thue suat gtgt") and ":" in line:
            m = re.search(r"(\d+)%.*:\s*([\d.]+)", line)
            if m:
                vat_rate = int(m.group(1))
                vat_amount = _parse_vnd(m.group(2))
                vat_q = line
            continue

        if fl.startswith("tong tien thanh toan") and ":" in line:
            total = _parse_vnd(line.split(":", 1)[1])
            total_q = line
            continue

        if fl.startswith("so tien viet") and ":" in line:
            joined = _join_wrapped_lines(lines, i, ("nguoi ban", "ngui ban", "dai dien"))
            total_words = joined.split(":", 1)[1].strip().rstrip(".")
            total_words_q = joined
            continue

        if (fl.startswith("nguoi ban hang") or fl.startswith("ngui ban hang")) and ":" in line:
            seller_signer = line.split(":", 1)[1].strip()
            seller_signer_q = line
            continue

    return {
        "series": _leaf(series_val, series_quote),
        "number": _leaf(number_val, series_quote),
        "issue_date": _leaf(issue_date_val, issue_date_quote),
        "seller": {
            "company": _leaf(seller_company, seller_company_q),
            "tax_code": _leaf(seller_mst, seller_mst_q),
            "address": _leaf(seller_addr, seller_addr_q),
            "phone": _leaf(seller_phone, seller_phone_q),
            "email": _leaf(seller_email, seller_email_q),
            "bank_account": _leaf(seller_stk, seller_bank_q),
            "bank_name": _leaf(seller_bank, seller_bank_q),
        },
        "seller_signer": _leaf(seller_signer, seller_signer_q),
        "buyer_name": _leaf(buyer_name, buyer_name_q),
        "buyer": {
            "company": _leaf(buyer_company, buyer_company_q),
            "tax_code": _leaf(buyer_mst, buyer_mst_q),
            "address": _leaf(buyer_addr, buyer_addr_q),
            "phone": _leaf(None, ""),
            "email": _leaf(None, ""),
            "bank_account": _leaf(None, ""),
            "bank_name": _leaf(None, ""),
        },
        "payment_method": _leaf(payment_method, payment_method_q),
        "items": items,
        "subtotal": _leaf(subtotal, subtotal_q),
        "vat_rate": _leaf(vat_rate, vat_q),
        "vat_amount": _leaf(vat_amount, vat_q),
        "total": _leaf(total, total_q),
        "total_in_words": _leaf(total_words, total_words_q),
    }


def _empty_contract_party() -> dict[str, Any]:
    return {
        "company": _leaf("", ""),
        "tax_code": _leaf("", ""),
        "address": _leaf("", ""),
        "representative": _leaf("", ""),
        "position": _leaf("", ""),
        "id_number": _leaf("", ""),
        "phone": _leaf("", ""),
        "email": _leaf("", ""),
        "bank_account": _leaf("", ""),
        "bank_name": _leaf("", ""),
    }


def _extract_contract_rules(masked_text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in masked_text.splitlines() if ln.strip()]
    folded_all = _fold(masked_text)
    contract_number, contract_number_q = "", ""
    contract_type = "dich_vu" if "cung cap dich vu" in folded_all else "mua_ban"
    contract_type_q = next((ln for ln in lines if "hop dong" in _fold(ln)), "")
    sign_date, sign_date_q = "", ""
    party_a = _empty_contract_party()
    party_b = _empty_contract_party()
    subject, subject_q = "", ""
    value, value_words, value_q = 0, "", ""
    start_date, end_date, duration_q = "", "", ""
    payment_days, payment_q = 0, ""
    penalty_rate, penalty_q = 0, ""

    cur_party: dict[str, Any] | None = None
    clause_stops = ("dieu ", "diu ", "dai dien ben", "hai ben ")

    for i, line in enumerate(lines):
        fl = _fold(line)

        if fl.startswith("so:") and not contract_number:
            contract_number = line.split(":", 1)[1].strip()
            contract_number_q = line
            continue

        if fl.startswith("hom nay") and not sign_date:
            parsed = _parse_vn_date(line)
            if parsed:
                sign_date, sign_date_q = parsed, line
            continue

        if fl.startswith("ben a (") and ":" in line:
            cur_party = party_a
            cur_party["company"] = _leaf(line.split(":", 1)[1].strip(), line)
            continue

        if fl.startswith("ben b (") and ":" in line:
            cur_party = party_b
            cur_party["company"] = _leaf(line.split(":", 1)[1].strip(), line)
            continue

        if fl.startswith("hai ben"):
            cur_party = None
            continue

        if cur_party is not None:
            if (fl.startswith("ma so thu") or fl.startswith("mst")) and ":" in line:
                cur_party["tax_code"] = _leaf(line.split(":", 1)[1].strip(), line)
            elif fl.startswith("dia chi") and ":" in line:
                cur_party["address"] = _leaf(line.split(":", 1)[1].strip(), line)
            elif fl.startswith("dai di") and ":" in line:
                m = re.search(
                    r":\s*(?:(?:Ông|Ong|Bà|Ba)\s+)?(.+?)\s+Ch\S+\s+v\S+:\s*(.+)$",
                    line,
                    re.IGNORECASE,
                )
                if m:
                    cur_party["representative"] = _leaf(m.group(1).strip(), line)
                    cur_party["position"] = _leaf(m.group(2).strip(), line)
            elif fl.startswith("so cccd") and ":" in line:
                cur_party["id_number"] = _leaf(line.split(":", 1)[1].strip(), line)
            elif (fl.startswith("dien thoai") or fl.startswith("din thoai")) and ":" in line:
                m = re.search(r":\s*(.+?)\s+Email:\s*(\S+)$", line, re.IGNORECASE)
                if m:
                    cur_party["phone"] = _leaf(m.group(1).strip(), line)
                    cur_party["email"] = _leaf(m.group(2).strip(), line)
            elif fl.startswith("so tai kho") and ":" in line:
                m = re.search(r":\s*(\S+)\s+tai\s+(.+)$", line, re.IGNORECASE)
                if not m:
                    m = re.search(r":\s*(\S+)\s+\S+\s+(.+)$", line)
                if m:
                    cur_party["bank_account"] = _leaf(m.group(1).strip(), line)
                    cur_party["bank_name"] = _leaf(m.group(2).strip(), line)
            continue

        if fl.startswith(("dieu 1.", "diu 1.")):
            body = _join_wrapped_lines(lines, i + 1, clause_stops) if i + 1 < len(lines) else ""
            if ":" in body:
                subject = body.split(":", 1)[1].strip().rstrip(".")
                subject_q = body
            continue

        if fl.startswith(("dieu 2.", "diu 2.")):
            body = _join_wrapped_lines(lines, i + 1, clause_stops) if i + 1 < len(lines) else ""
            m_val = re.search(r"([\d.]{5,})", body)
            if m_val:
                value = _parse_vnd(m_val.group(1))
            m_words = re.search(r":\s*([^)]+)\)", body)
            if m_words:
                value_words = m_words.group(1).strip().rstrip(".")
            value_q = body
            continue

        if fl.startswith(("dieu 3.", "diu 3.")):
            body = _join_wrapped_lines(lines, i + 1, clause_stops) if i + 1 < len(lines) else ""
            dates = _DATE_DMY_RE.findall(body)
            if len(dates) >= 2:
                d1, m1, y1 = (int(x) for x in dates[0])
                d2, m2, y2 = (int(x) for x in dates[1])
                start_date = f"{y1:04d}-{m1:02d}-{d1:02d}"
                end_date = f"{y2:04d}-{m2:02d}-{d2:02d}"
                duration_q = body
            continue

        if fl.startswith(("dieu 4.", "diu 4.")):
            body = _join_wrapped_lines(lines, i + 1, clause_stops) if i + 1 < len(lines) else ""
            m_days = re.search(r"\b(\d{1,3})\s+ng", _fold(body))
            if m_days:
                payment_days = int(m_days.group(1))
                payment_q = body
            continue

        if fl.startswith(("dieu 5.", "diu 5.")):
            body = _join_wrapped_lines(lines, i + 1, clause_stops) if i + 1 < len(lines) else ""
            m_pen = re.search(r"(\d+)%", body)
            if m_pen:
                penalty_rate = int(m_pen.group(1))
                penalty_q = body
            continue

    return {
        "contract_number": _leaf(contract_number, contract_number_q),
        "contract_type": _leaf(contract_type, contract_type_q),
        "sign_date": _leaf(sign_date, sign_date_q),
        "party_a": party_a,
        "party_b": party_b,
        "subject": _leaf(subject, subject_q),
        "value": _leaf(value, value_q),
        "value_in_words": _leaf(value_words, value_q),
        "start_date": _leaf(start_date, duration_q),
        "end_date": _leaf(end_date, duration_q),
        "payment_days": _leaf(payment_days, payment_q),
        "penalty_rate": _leaf(penalty_rate, penalty_q),
    }


def _extract_via_llm(masked_text: str, doc_type: DocType) -> dict[str, Any]:
    """Gọi OpenAI-compatible API (Ollama / 9Router / Cloud) CHỈ với `masked_text`."""
    base_url = os.environ.get("THUKY_LLM_BASE_URL", "").rstrip("/")
    api_key = os.environ.get("THUKY_LLM_API_KEY", "ollama")
    model = os.environ.get("THUKY_LLM_MODEL", "qwen2.5:7b")
    if not base_url:
        raise RuntimeError("Thiếu biến môi trường THUKY_LLM_BASE_URL.")

    schema_hint = (
        "InvoiceFields: series, number, issue_date (YYYY-MM-DD), seller{company, tax_code, "
        "address, phone, email, bank_account, bank_name}, seller_signer, buyer_name, "
        "buyer{company, tax_code, address, phone, email, bank_account, bank_name}, "
        "payment_method, items[{description, unit, quantity, unit_price, amount}], "
        "subtotal, vat_rate, vat_amount, total, total_in_words"
        if doc_type == "invoice"
        else "ContractFields: contract_number, contract_type (mua_ban|dich_vu), sign_date, "
        "party_a{company, tax_code, address, representative, position, id_number, phone, "
        "email, bank_account, bank_name}, party_b{...}, subject, value, value_in_words, "
        "start_date, end_date, payment_days, penalty_rate"
    )
    prompt = (
        "Trích xuất JSON theo schema dưới đây từ văn bản ĐÃ CHE PII (giữ nguyên các token "
        "[TEN_1], [MST_1], [CCCD_1], [SDT_1], [STK_1], [EMAIL_1], [DIACHI_1] nguyên vẹn). "
        'Mỗi trường lá bọc dạng {"value": ..., "source_quote": "..."}.\n'
        f"Schema ({doc_type}): {schema_hint}\n\nVăn bản:\n{masked_text}"
    )

    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Bạn là bộ trích xuất JSON chính xác, chỉ trả JSON."},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=60.0,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    return parsed.get("fields", parsed) if isinstance(parsed, dict) else {}


def extract_document(raw_text: str, mode: ExtractMode = "auto") -> ExtractionOutcome:
    """Luồng chuẩn: Mask PII → Phân loại → Trích xuất trên text đã che → Unmask → Đối soát."""
    mask_result = mask_text(raw_text)
    doc_type = classify_doc_type(mask_result.masked_text)

    llm_ready = bool(os.environ.get("THUKY_LLM_BASE_URL"))
    use_llm = mode == "llm" or (mode == "auto" and llm_ready)

    if use_llm:
        masked_fields = _extract_via_llm(mask_result.masked_text, doc_type)
        extractor_used = f"llm:{os.environ.get('THUKY_LLM_MODEL', 'custom')}"
    else:
        masked_fields = (
            _extract_invoice_rules(mask_result.masked_text)
            if doc_type == "invoice"
            else _extract_contract_rules(mask_result.masked_text)
        )
        extractor_used = "rule-local-v1"

    unmasked_fields = unmask_data(masked_fields, mask_result.vault)
    checks = reconcile(doc_type, unmasked_fields)
    return ExtractionOutcome(
        doc_type=doc_type,
        extractor_used=extractor_used,
        mask_result=mask_result,
        masked_fields=masked_fields,
        fields=unmasked_fields,
        checks=checks,
    )
