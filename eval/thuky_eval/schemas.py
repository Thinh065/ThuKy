"""Schema đáp án (ground truth) cho bộ hồ sơ giả.

Tuần 1 sẽ dùng lại `InvoiceFields` / `ContractFields` làm JSON schema cho bước trích xuất,
để đáp án và kết quả trích xuất luôn cùng một hình dạng.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

DocType = Literal["invoice", "contract"]
PiiKind = Literal["TEN", "CCCD", "SDT", "MST", "STK", "EMAIL", "DIACHI"]


class PiiSpan(BaseModel):
    """Một giá trị PII Guard bắt buộc phải che. `value` là chuỗi in nguyên văn trên giấy."""

    kind: PiiKind
    value: str


class LineItem(BaseModel):
    description: str
    unit: str
    quantity: int
    unit_price: int
    amount: int


class InvoiceParty(BaseModel):
    company: str | None = Field(description="Tên đơn vị; None nếu người mua là cá nhân")
    tax_code: str | None
    address: str
    phone: str | None = Field(description="SĐT dạng chuẩn 0xxxxxxxxx")
    email: str | None
    bank_account: str | None
    bank_name: str | None


class InvoiceFields(BaseModel):
    series: str = Field(description="Ký hiệu hóa đơn, ví dụ 1C26TAB")
    number: str
    issue_date: date
    seller: InvoiceParty
    seller_signer: str
    buyer_name: str = Field(description="Họ tên người mua hàng")
    buyer: InvoiceParty
    payment_method: str
    items: list[LineItem]
    subtotal: int
    vat_rate: int = Field(description="Thuế suất GTGT, đơn vị %")
    vat_amount: int
    total: int
    total_in_words: str


class ContractParty(BaseModel):
    company: str
    tax_code: str
    address: str
    representative: str
    position: str
    id_number: str = Field(description="Số CCCD của người đại diện")
    phone: str = Field(description="SĐT dạng chuẩn 0xxxxxxxxx")
    email: str
    bank_account: str
    bank_name: str


class ContractFields(BaseModel):
    contract_number: str
    contract_type: Literal["mua_ban", "dich_vu"]
    sign_date: date
    party_a: ContractParty
    party_b: ContractParty
    subject: str
    value: int
    value_in_words: str
    start_date: date
    end_date: date
    payment_days: int
    penalty_rate: int = Field(
        description="% giá trị phần nghĩa vụ bị vi phạm (Luật Thương mại: tối đa 8%)"
    )


class DocTruth(BaseModel):
    doc_id: str
    doc_type: DocType
    fields: InvoiceFields | ContractFields
    pii: list[PiiSpan]


class ManifestEntry(BaseModel):
    doc_id: str
    doc_type: DocType
    pdf: str
    images: list[str]
    truth: str


class Manifest(BaseModel):
    generator_version: str
    seed: int
    docs: list[ManifestEntry]
