"""Xuất chứng từ đã duyệt của ThưKý sang Word (.docx chuẩn OOXML) và Excel (.csv UTF-8 BOM).

Thuần thư viện chuẩn Python (0 phụ thuộc ngoài), tương thích Microsoft Word, LibreOffice,
Google Docs và Excel trên Windows (UTF-8 BOM không lỗi dấu tiếng Việt).
"""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape

from thuky_api.reconcile import unwrap

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

_ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>
"""


def _val(obj: dict[str, Any], *path: str, default: str = "") -> str:
    cur: Any = obj
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    raw = unwrap(cur)
    if raw is None:
        return default
    return str(raw)


def _vnd(raw: Any) -> str:
    val = unwrap(raw)
    try:
        num = round(float(val))
    except (TypeError, ValueError):
        return str(val or "0")
    return f"{num:,}".replace(",", ".") + " đ"


def _p(text: str, *, bold: bool = False, align: str = "left", size_half_pt: int = 24) -> str:
    jc = f'<w:jc w:val="{align}"/>' if align != "left" else ""
    b_tag = "<w:b/>" if bold else ""
    return (
        "<w:p>"
        f'<w:pPr>{jc}<w:spacing w:after="100"/></w:pPr>'
        "<w:r>"
        f'<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
        f'{b_tag}<w:sz w:val="{size_half_pt}"/></w:rPr>'
        f'<w:t xml:space="preserve">{escape(text)}</w:t>'
        "</w:r></w:p>"
    )


def _table(headers: list[str], rows: list[list[str]]) -> str:
    borders = (
        "<w:tblBorders>"
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        "</w:tblBorders>"
    )
    all_rows = [(headers, True), *((r, False) for r in rows)]
    row_xml: list[str] = []
    for cells, is_hdr in all_rows:
        c_xml = "".join(
            "<w:tc><w:tcPr><w:tcMar>"
            '<w:top w:w="80" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/>'
            '<w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/>'
            "</w:tcMar></w:tcPr>"
            f"{_p(cell, bold=is_hdr, size_half_pt=20)}</w:tc>"
            for cell in cells
        )
        row_xml.append(f"<w:tr>{c_xml}</w:tr>")
    return (
        "<w:tbl>"
        f'<w:tblPr><w:tblW w:w="9500" w:type="dxa"/>{borders}</w:tblPr>'
        f"{''.join(row_xml)}</w:tbl>"
    )


def _csv_safe(value: Any) -> Any:
    """Chống CSV Formula Injection khi mở bằng Excel (ô mở đầu bằng =, +, -, @, tab, CR)."""
    if not isinstance(value, str) or not value:
        return value
    stripped = value.lstrip(" ")
    if stripped and stripped[0] in ("=", "+", "-", "@", "\t", "\r"):
        if stripped[0] == "-" and stripped[1:].replace(".", "", 1).isdigit():
            return value
        return "'" + value
    return value


def build_docx_bytes(doc_type: str, doc_id: str, fields: dict[str, Any]) -> bytes:
    """Sinh file `.docx` chuẩn văn bản văn phòng Việt từ JSON đã trích xuất/duyệt."""
    body: list[str] = [
        _p("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", bold=True, align="center", size_half_pt=24),
        _p("Độc lập - Tự do - Hạnh phúc", bold=True, align="center", size_half_pt=24),
        _p("──────────", align="center", size_half_pt=20),
    ]

    if doc_type == "invoice":
        body.extend(
            [
                _p(
                    "PHIẾU ĐỀ NGHỊ THANH TOÁN & BẢNG KÊ HÓA ĐƠN",
                    bold=True,
                    align="center",
                    size_half_pt=28,
                ),
                _p(
                    f"Mã hồ sơ ThưKý: {doc_id} · Ký hiệu: {_val(fields, 'series')} · "
                    f"Số HĐ: {_val(fields, 'number')} · Ngày: {_val(fields, 'issue_date')}",
                    align="center",
                    size_half_pt=21,
                ),
                _p(f"Đơn vị bán hàng: {_val(fields, 'seller', 'company')}", bold=True),
                _p(
                    f"MST: {_val(fields, 'seller', 'tax_code')}  |  "
                    f"SĐT: {_val(fields, 'seller', 'phone')}  |  "
                    f"Email: {_val(fields, 'seller', 'email')}"
                ),
                _p(
                    f"Tài khoản thụ hưởng: {_val(fields, 'seller', 'bank_account')} — "
                    f"{_val(fields, 'seller', 'bank_name')}"
                ),
                _p(
                    f"Người mua hàng: {_val(fields, 'buyer_name')}  |  "
                    f"Đơn vị: {_val(fields, 'buyer', 'company') or 'Cá nhân'}  |  "
                    f"Hình thức TT: {_val(fields, 'payment_method')}"
                ),
            ]
        )
        items = fields.get("items") or []
        rows: list[list[str]] = []
        for idx, it in enumerate(items, start=1):
            if not isinstance(it, dict):
                continue
            rows.append(
                [
                    str(idx),
                    _val(it, "description"),
                    _val(it, "unit"),
                    _val(it, "quantity"),
                    _vnd(it.get("unit_price")),
                    _vnd(it.get("amount")),
                ]
            )
        if rows:
            body.append(
                _table(["STT", "Hàng hóa, dịch vụ", "ĐVT", "SL", "Đơn giá", "Thành tiền"], rows)
            )
        body.extend(
            [
                _p(f"Cộng tiền hàng: {_vnd(fields.get('subtotal'))}", align="right"),
                _p(
                    f"Thuế GTGT ({_val(fields, 'vat_rate')}%): {_vnd(fields.get('vat_amount'))}",
                    align="right",
                ),
                _p(
                    f"Tổng tiền thanh toán: {_vnd(fields.get('total'))}",
                    bold=True,
                    align="right",
                    size_half_pt=26,
                ),
                _p(f"Bằng chữ: {_val(fields, 'total_in_words')}"),
            ]
        )
    else:
        body.extend(
            [
                _p("PHIẾU TÓM TẮT & RÀ SOÁT HỢP ĐỒNG", bold=True, align="center", size_half_pt=28),
                _p(
                    f"Số hợp đồng: {_val(fields, 'contract_number')} · "
                    f"Ngày ký: {_val(fields, 'sign_date')} · Mã ThưKý: {doc_id}",
                    align="center",
                    size_half_pt=21,
                ),
                _p(f"Bên A: {_val(fields, 'party_a', 'company')}", bold=True),
                _p(
                    f"MST: {_val(fields, 'party_a', 'tax_code')} | Đại diện: "
                    f"{_val(fields, 'party_a', 'representative')} "
                    f"({_val(fields, 'party_a', 'position')}) "
                    f"| CCCD: {_val(fields, 'party_a', 'id_number')}"
                ),
                _p(f"Bên B: {_val(fields, 'party_b', 'company')}", bold=True),
                _p(
                    f"MST: {_val(fields, 'party_b', 'tax_code')} | Đại diện: "
                    f"{_val(fields, 'party_b', 'representative')} "
                    f"({_val(fields, 'party_b', 'position')}) "
                    f"| CCCD: {_val(fields, 'party_b', 'id_number')}"
                ),
                _p(f"Nội dung hợp đồng: {_val(fields, 'subject')}"),
                _p(
                    f"Giá trị hợp đồng: {_vnd(fields.get('value'))} "
                    f"({_val(fields, 'value_in_words')})",
                    bold=True,
                ),
                _p(
                    f"Thời hạn: {_val(fields, 'start_date')} → {_val(fields, 'end_date')}  |  "
                    f"Thanh toán: {_val(fields, 'payment_days')} ngày  |  "
                    f"Phạt vi phạm: {_val(fields, 'penalty_rate')}%"
                ),
            ]
        )

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    body.append(_p(f"Xuất tự động từ ThưKý lúc {now_str}.", align="right", size_half_pt=18))

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body)}"
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1417"/></w:sectPr>'
        "</w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", _ROOT_RELS_XML)
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
    return buf.getvalue()


def build_csv_bytes(doc_type: str, doc_id: str, fields: dict[str, Any]) -> bytes:
    """Xuất CSV có UTF-8 BOM để mở trực tiếp bằng Microsoft Excel không lỗi font tiếng Việt."""
    out = io.StringIO()
    writer = csv.writer(out)
    if doc_type == "invoice":
        writer.writerow(
            [
                "doc_id",
                "series",
                "number",
                "issue_date",
                "seller",
                "seller_mst",
                "stt",
                "description",
                "unit",
                "quantity",
                "unit_price",
                "amount",
                "vat_rate",
                "total",
            ]
        )
        items = fields.get("items") or []
        for idx, it in enumerate(items, start=1):
            if not isinstance(it, dict):
                continue
            writer.writerow(
                [
                    _csv_safe(doc_id),
                    _csv_safe(_val(fields, "series")),
                    _csv_safe(_val(fields, "number")),
                    _csv_safe(_val(fields, "issue_date")),
                    _csv_safe(_val(fields, "seller", "company")),
                    _csv_safe(_val(fields, "seller", "tax_code")),
                    idx,
                    _csv_safe(_val(it, "description")),
                    _csv_safe(_val(it, "unit")),
                    _csv_safe(_val(it, "quantity")),
                    _csv_safe(_val(it, "unit_price")),
                    _csv_safe(_val(it, "amount")),
                    _csv_safe(_val(fields, "vat_rate")),
                    _csv_safe(_val(fields, "total")),
                ]
            )
    else:
        writer.writerow(["field", "value"])
        for key, label in (
            ("contract_number", "Số hợp đồng"),
            ("contract_type", "Loại hợp đồng"),
            ("sign_date", "Ngày ký"),
            ("start_date", "Ngày bắt đầu"),
            ("end_date", "Ngày kết thúc"),
            ("subject", "Nội dung"),
            ("value", "Giá trị (VND)"),
            ("payment_days", "Hạn thanh toán (ngày)"),
            ("penalty_rate", "Phạt vi phạm (%)"),
        ):
            writer.writerow([label, _csv_safe(_val(fields, key))])
        writer.writerow(["Bên A", _csv_safe(_val(fields, "party_a", "company"))])
        writer.writerow(["MST Bên A", _csv_safe(_val(fields, "party_a", "tax_code"))])
        writer.writerow(["Bên B", _csv_safe(_val(fields, "party_b", "company"))])
        writer.writerow(["MST Bên B", _csv_safe(_val(fields, "party_b", "tax_code"))])
    return out.getvalue().encode("utf-8-sig")
