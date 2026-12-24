"""Kiểm thử cho packages/pii_guard trên cả mẫu viết tay lẫn hồ sơ sinh từ thuky_eval."""

from __future__ import annotations

from pii_guard import PiiVault, mask_text, unmask_data, unmask_text
from thuky_eval.documents import build_contract, build_invoice
from thuky_eval.fakers import VnFaker
from thuky_eval.layout import Line


def _blocks_to_text(blocks: list[object]) -> str:
    return "\n".join(b.text for b in blocks if isinstance(b, Line))


def test_mask_and_unmask_contract_roundtrip() -> None:
    sample = (
        "BÊN A (BÊN MUA): CÔNG TY CỔ PHẦN SAO VIỆT\n"
        "Mã số thuế: 0316482910-001\n"
        "Địa chỉ: Số 128/4 Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh\n"
        "Đại diện: Ông Lê Quốc Hùng    Chức vụ: Giám đốc\n"
        "Số CCCD: 079088012345\n"
        "Điện thoại: +84 908 412 739    Email: ketoan@saoviet.vn\n"
        "Số tài khoản: 19036482910018 tại Ngân hàng TMCP Kỹ thương Việt Nam (Techcombank)\n"
        "ĐẠI DIỆN BÊN A: Lê Quốc Hùng\n"
    )
    res = mask_text(sample)

    for secret in (
        "0316482910-001",
        "Số 128/4 Nguyễn Huệ, Phường Sài Gòn, Thành phố Hồ Chí Minh",
        "Lê Quốc Hùng",
        "079088012345",
        "+84 908 412 739",
        "ketoan@saoviet.vn",
        "19036482910018",
    ):
        assert secret not in res.masked_text

    # Tên xuất hiện 2 lần phải dùng đúng cùng một token [TEN_1]
    assert res.masked_text.count("[TEN_1]") == 2
    assert unmask_text(res.masked_text, res.vault) == sample


def test_multiline_wrapped_address() -> None:
    wrapped = (
        "Địa chỉ: Số 214/12 Đường Cách Mạng Tháng Tám,\n"
        "Phường Bến Thành, Thành phố Hồ Chí Minh\n"
        "Điện thoại: 0912.345.678\n"
    )
    res = mask_text(wrapped)
    assert "Cách Mạng Tháng Tám" not in res.masked_text
    assert "Phường Bến Thành" not in res.masked_text
    assert "0912.345.678" not in res.masked_text
    assert "[DIACHI_1]" in res.masked_text
    assert "[SDT_1]" in res.masked_text


def test_unmask_nested_extracted_json_and_vault_serialization() -> None:
    res = mask_text("Họ tên người mua hàng: Nguyễn Thị Thu Hà\nMã số thuế: 0108923415\n")
    serialized = res.vault.to_dict()
    reloaded = PiiVault.from_dict(serialized)

    llm_output = {
        "fields": {
            "buyer_name": {"value": "[TEN_1]", "source_quote": "Họ tên người mua hàng: [TEN_1]"},
            "buyer": {"tax_code": {"value": "[MST_1]", "source_quote": "Mã số thuế: [MST_1]"}},
        }
    }
    restored = unmask_data(llm_output, reloaded)
    assert restored["fields"]["buyer_name"]["value"] == "Nguyễn Thị Thu Hà"
    assert restored["fields"]["buyer_name"]["source_quote"] == (
        "Họ tên người mua hàng: Nguyễn Thị Thu Hà"
    )
    assert restored["fields"]["buyer"]["tax_code"]["value"] == "0108923415"


def test_100_percent_pii_recall_on_synthetic_invoices_and_contracts() -> None:
    vf = VnFaker(2026)
    leaked_cases: list[tuple[str, list[str]]] = []
    for i in range(1, 21):
        for doc_type, builder in (("invoice", build_invoice), ("contract", build_contract)):
            truth, blocks = builder(vf, f"{doc_type}-{i:03d}", i)
            res = mask_text(_blocks_to_text(blocks))
            leaked = res.leaked(span.value for span in truth.pii)
            if leaked:
                leaked_cases.append((truth.doc_id, leaked))
    assert leaked_cases == []
