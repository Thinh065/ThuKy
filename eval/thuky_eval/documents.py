"""Dựng một hóa đơn / hợp đồng giả: trả về đáp án (DocTruth) và bố cục in (list[Block]).

Mọi giá trị PII trong `DocTruth.pii` đều là chuỗi in nguyên văn trong bố cục,
nên test có thể kiểm tra chúng xuất hiện đúng trong chữ trích từ PDF.
"""

from __future__ import annotations

import string
from datetime import date, timedelta
from typing import Literal

from thuky_eval.fakers import POSITIONS, Company, Phone, VnFaker
from thuky_eval.layout import Block, Line, Spacer, Table, money
from thuky_eval.schemas import (
    ContractFields,
    ContractParty,
    DocTruth,
    InvoiceFields,
    InvoiceParty,
    LineItem,
    PiiKind,
    PiiSpan,
)
from thuky_eval.vn_words import so_tien_bang_chu

# (tên hàng, đơn vị tính, giá thấp nhất, giá cao nhất) – giá làm tròn nghìn đồng
GOODS = (
    ("Giấy in A4 Double A 70gsm", "Ram", 70_000, 95_000),
    ("Mực in HP 107A", "Hộp", 600_000, 950_000),
    ("Bàn làm việc gỗ MDF 1m2", "Cái", 1_500_000, 3_200_000),
    ("Ghế xoay văn phòng lưng lưới", "Cái", 800_000, 2_100_000),
    ("Dịch vụ bảo trì máy lạnh", "Lần", 300_000, 650_000),
    ("Màn hình Dell 24 inch", "Cái", 3_000_000, 5_200_000),
    ("Cáp mạng Cat6 (305m)", "Thùng", 1_200_000, 2_100_000),
    ("Nước uống đóng bình 20L", "Bình", 50_000, 75_000),
    ("Dịch vụ vận chuyển nội thành", "Chuyến", 400_000, 950_000),
    ("Bìa còng hồ sơ 7cm", "Cái", 40_000, 65_000),
)

SUBJECTS_MUA_BAN = (
    "cung cấp và lắp đặt {n} bộ bàn ghế văn phòng",
    "cung cấp {n} bộ máy tính để bàn kèm màn hình",
    "cung cấp thiết bị mạng và tủ rack cho văn phòng",
    "cung cấp {n} máy lạnh treo tường 1,5 HP kèm vật tư lắp đặt",
)
SUBJECTS_DICH_VU = (
    "bảo trì hệ thống máy lạnh định kỳ hằng quý",
    "thiết kế và vận hành website bán hàng",
    "vệ sinh văn phòng định kỳ hằng tuần",
    "kế toán, lập báo cáo thuế và báo cáo tài chính năm 2027",
    "vận chuyển hàng hóa nội thành theo đơn đặt hàng",
)


class _PiiCollector:
    def __init__(self) -> None:
        self._spans: list[PiiSpan] = []

    def add(self, kind: PiiKind, value: str | None) -> str:
        if value and not any(s.kind == kind and s.value == value for s in self._spans):
            self._spans.append(PiiSpan(kind=kind, value=value))
        return value or ""

    @property
    def spans(self) -> list[PiiSpan]:
        return list(self._spans)


def _date_text(d: date) -> str:
    return f"Ngày {d:%d} tháng {d:%m} năm {d:%Y}"


def _random_date(vf: VnFaker, start: date, days: int) -> date:
    return start + timedelta(days=vf.rng.randint(0, days))


def build_invoice(vf: VnFaker, doc_id: str, seq: int) -> tuple[DocTruth, list[Block]]:
    rng = vf.rng
    pii = _PiiCollector()

    seller = vf.company()
    seller_phone = vf.phone()
    seller_email = vf.company_email(seller)
    seller_account, seller_bank = vf.bank_account()
    signer = vf.person()

    buyer_person = vf.person()
    buyer_is_company = rng.random() < 0.65
    buyer_company: Company | None = (
        vf.company(exclude_brand=seller.brand) if buyer_is_company else None
    )
    buyer_address = buyer_company.address if buyer_company else vf.address(vf.province_code())

    items: list[LineItem] = []
    for name, unit, low, high in rng.sample(GOODS, k=rng.randint(1, 4)):
        quantity = rng.randint(1, 40)
        price = rng.randint(low // 1000, high // 1000) * 1000
        items.append(LineItem(description=name, unit=unit, quantity=quantity, unit_price=price,
                              amount=quantity * price))
    subtotal = sum(i.amount for i in items)
    vat_rate = rng.choice((8, 10))
    vat_amount = round(subtotal * vat_rate / 100)
    total = subtotal + vat_amount
    issue_date = _random_date(vf, date(2026, 1, 5), 330)
    series = "1C26T" + "".join(rng.choice(string.ascii_uppercase) for _ in range(2))
    number = f"{rng.randint(1, 9_999_999):07d}"

    fields = InvoiceFields(
        series=series,
        number=number,
        issue_date=issue_date,
        seller=InvoiceParty(company=seller.name, tax_code=seller.tax_code, address=seller.address,
                            phone=seller_phone.normalized, email=seller_email,
                            bank_account=seller_account, bank_name=seller_bank),
        seller_signer=signer.full_name,
        buyer_name=buyer_person.full_name,
        buyer=InvoiceParty(company=buyer_company.name if buyer_company else None,
                           tax_code=buyer_company.tax_code if buyer_company else None,
                           address=buyer_address, phone=None, email=None, bank_account=None,
                           bank_name=None),
        payment_method=rng.choice(("TM/CK", "CK")),
        items=items,
        subtotal=subtotal,
        vat_rate=vat_rate,
        vat_amount=vat_amount,
        total=total,
        total_in_words=so_tien_bang_chu(total),
    )

    blocks: list[Block] = [
        Line("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", "title"),
        Line("(Bản thể hiện của hóa đơn điện tử)", "small"),
        Line(f"Ký hiệu: {series}    Số: {number}", "center"),
        Line(_date_text(issue_date), "center"),
        Spacer(),
        Line(f"Đơn vị bán hàng: {seller.name}", "heading"),
        Line(f"Mã số thuế: {pii.add('MST', seller.tax_code)}"),
        Line(f"Địa chỉ: {pii.add('DIACHI', seller.address)}"),
        Line(f"Điện thoại: {pii.add('SDT', seller_phone.printed)}    "
             f"Email: {pii.add('EMAIL', seller_email)}"),
        Line(f"Số tài khoản: {pii.add('STK', seller_account)} tại {seller_bank}"),
        Spacer(),
        Line(f"Họ tên người mua hàng: {pii.add('TEN', buyer_person.full_name)}"),
    ]
    if buyer_company:
        blocks += [
            Line(f"Tên đơn vị: {buyer_company.name}"),
            Line(f"Mã số thuế: {pii.add('MST', buyer_company.tax_code)}"),
        ]
    blocks += [
        Line(f"Địa chỉ: {pii.add('DIACHI', buyer_address)}"),
        Line(f"Hình thức thanh toán: {fields.payment_method}"),
        Spacer(),
        Table(
            header=("STT", "Tên hàng hóa, dịch vụ", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền"),
            rows=tuple(
                (str(i), it.description, it.unit, str(it.quantity), money(it.unit_price),
                 money(it.amount))
                for i, it in enumerate(items, start=1)
            ),
            widths=(0.06, 0.38, 0.09, 0.11, 0.16, 0.20),
            aligns=("C", "L", "C", "R", "R", "R"),
        ),
        Spacer(0.4),
        Line(f"Cộng tiền hàng: {money(subtotal)}", "right"),
        Line(f"Thuế suất GTGT: {vat_rate}%    Tiền thuế GTGT: {money(vat_amount)}", "right"),
        Line(f"Tổng tiền thanh toán: {money(total)}", "right_bold"),
        Line(f"Số tiền viết bằng chữ: {fields.total_in_words}."),
        Spacer(),
        Line(f"Người bán hàng (ký, ghi rõ họ tên): {pii.add('TEN', signer.full_name)}"),
    ]
    truth = DocTruth(doc_id=doc_id, doc_type="invoice", fields=fields, pii=pii.spans)
    return truth, blocks


def _contract_party(vf: VnFaker, company: Company) -> tuple[ContractParty, str, Phone]:
    rep = vf.person()
    phone = vf.phone()
    account, bank = vf.bank_account()
    party = ContractParty(
        company=company.name,
        tax_code=company.tax_code,
        address=company.address,
        representative=rep.full_name,
        position=vf.rng.choice(POSITIONS),
        id_number=vf.cccd(rep, vf.province_code()),
        phone=phone.normalized,
        email=vf.company_email(company),
        bank_account=account,
        bank_name=bank,
    )
    return party, rep.honorific, phone


def _party_blocks(label: str, p: ContractParty, honorific: str, phone: Phone,
                  pii: _PiiCollector) -> list[Block]:
    return [
        Line(f"{label}: {p.company.upper()}", "heading"),
        Line(f"Mã số thuế: {pii.add('MST', p.tax_code)}"),
        Line(f"Địa chỉ: {pii.add('DIACHI', p.address)}"),
        Line(f"Đại diện: {honorific} {pii.add('TEN', p.representative)}    Chức vụ: {p.position}"),
        Line(f"Số CCCD: {pii.add('CCCD', p.id_number)}"),
        Line(f"Điện thoại: {pii.add('SDT', phone.printed)}    Email: {pii.add('EMAIL', p.email)}"),
        Line(f"Số tài khoản: {pii.add('STK', p.bank_account)} tại {p.bank_name}"),
        Spacer(0.4),
    ]


def build_contract(vf: VnFaker, doc_id: str, seq: int) -> tuple[DocTruth, list[Block]]:
    rng = vf.rng
    pii = _PiiCollector()
    contract_type: Literal["mua_ban", "dich_vu"] = rng.choice(("mua_ban", "dich_vu"))
    buyer = vf.company()
    provider = vf.company(exclude_brand=buyer.brand)
    party_a, hon_a, phone_a = _contract_party(vf, buyer)
    party_b, hon_b, phone_b = _contract_party(vf, provider)

    template = rng.choice(SUBJECTS_MUA_BAN if contract_type == "mua_ban" else SUBJECTS_DICH_VU)
    subject = template.format(n=rng.randint(2, 30))
    value = rng.randint(40, 1000) * 500_000
    sign_date = _random_date(vf, date(2026, 1, 5), 300)
    start_date = sign_date + timedelta(days=rng.randint(0, 15))
    end_date = start_date + timedelta(days=rng.choice((90, 180, 365)))
    initials = "".join(w[0] for w in provider.brand.split()).upper()
    code = "HĐMB" if contract_type == "mua_ban" else "HĐDV"
    contract_number = f"{seq:02d}/{sign_date.year}/{code}-{initials}"
    payment_days = rng.choice((7, 10, 15, 30))
    penalty_rate = rng.randint(2, 8)
    city = buyer.address.rsplit(", ", 1)[-1]

    fields = ContractFields(
        contract_number=contract_number,
        contract_type=contract_type,
        sign_date=sign_date,
        party_a=party_a,
        party_b=party_b,
        subject=subject,
        value=value,
        value_in_words=so_tien_bang_chu(value),
        start_date=start_date,
        end_date=end_date,
        payment_days=payment_days,
        penalty_rate=penalty_rate,
    )
    title = (
        "HỢP ĐỒNG MUA BÁN HÀNG HÓA"
        if contract_type == "mua_ban"
        else "HỢP ĐỒNG CUNG CẤP DỊCH VỤ"
    )
    label_a = "BÊN A (BÊN MUA)" if contract_type == "mua_ban" else "BÊN A (BÊN SỬ DỤNG DỊCH VỤ)"
    label_b = "BÊN B (BÊN BÁN)" if contract_type == "mua_ban" else "BÊN B (BÊN CUNG CẤP DỊCH VỤ)"
    verb = "cung cấp" if contract_type == "mua_ban" else "thực hiện"

    blocks: list[Block] = [
        Line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "center_bold"),
        Line("Độc lập - Tự do - Hạnh phúc", "center"),
        Spacer(),
        Line(title, "title"),
        Line(f"Số: {contract_number}", "center"),
        Spacer(),
        Line(f"Hôm nay, {_date_text(sign_date).lower()}, tại {city}, chúng tôi gồm:"),
        Spacer(0.4),
        *_party_blocks(label_a, party_a, hon_a, phone_a, pii),
        *_party_blocks(label_b, party_b, hon_b, phone_b, pii),
        Line("Hai bên thống nhất ký kết hợp đồng với các điều khoản sau:"),
        Line("Điều 1. Nội dung hợp đồng", "heading"),
        Line(f"Bên B {verb} cho Bên A: {subject}."),
        Line("Điều 2. Giá trị hợp đồng", "heading"),
        Line(f"Tổng giá trị hợp đồng là {money(value)} đồng (Bằng chữ: {fields.value_in_words}), "
             "đã bao gồm thuế GTGT."),
        Line("Điều 3. Thời hạn thực hiện", "heading"),
        Line(f"Từ ngày {start_date:%d/%m/%Y} đến ngày {end_date:%d/%m/%Y}."),
        Line("Điều 4. Thanh toán", "heading"),
        Line(f"Bên A thanh toán bằng chuyển khoản trong vòng {payment_days} ngày kể từ ngày nhận "
             "đủ hóa đơn và chứng từ hợp lệ."),
        Line("Điều 5. Phạt vi phạm", "heading"),
        Line(f"Bên vi phạm nghĩa vụ chịu phạt {penalty_rate}% giá trị phần nghĩa vụ hợp đồng bị "
             "vi phạm."),
        Line("Điều 6. Điều khoản chung", "heading"),
        Line("Hợp đồng được lập thành 02 bản có giá trị pháp lý như nhau, mỗi bên giữ 01 bản."),
        Spacer(),
        Line(f"ĐẠI DIỆN BÊN A: {party_a.representative}    "
             f"ĐẠI DIỆN BÊN B: {party_b.representative}", "center_bold"),
    ]
    truth = DocTruth(doc_id=doc_id, doc_type="contract", fields=fields, pii=pii.spans)
    return truth, blocks
