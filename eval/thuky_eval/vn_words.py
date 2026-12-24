"""Đọc số tiền thành chữ tiếng Việt, theo cách ghi trên hóa đơn ("Số tiền viết bằng chữ").

Quy ước: dùng "nghìn" (không dùng "ngàn"), "linh" (không dùng "lẻ"), "mốt" và "tư"
khi hàng chục từ 2 trở lên, "lăm" khi hàng chục từ 1 trở lên. Nhóm nghìn/triệu toàn số 0
ở giữa thì bỏ qua, nhóm sau đó đọc đủ "không trăm": 1.000.005 → "một triệu không trăm linh năm".
"""

from __future__ import annotations

_DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")


def _read_triple(n: int, full: bool) -> list[str]:
    """Đọc một nhóm 3 chữ số (0..999). `full` = phải đọc cả "không trăm" khi hàng trăm bằng 0."""
    hundreds, tens, units = n // 100, (n // 10) % 10, n % 10
    words: list[str] = []
    if hundreds > 0 or full:
        words += [_DIGITS[hundreds], "trăm"]
    if tens == 0:
        if units > 0 and (hundreds > 0 or full):
            words.append("linh")
    elif tens == 1:
        words.append("mười")
    else:
        words += [_DIGITS[tens], "mươi"]
    if units > 0:
        if units == 1 and tens >= 2:
            words.append("mốt")
        elif units == 4 and tens >= 2:
            words.append("tư")
        elif units == 5 and tens >= 1:
            words.append("lăm")
        else:
            words.append(_DIGITS[units])
    return words


def _scale(group_index: int) -> str:
    """0 → "", 1 → nghìn, 2 → triệu, 3 → tỷ, 4 → nghìn tỷ, 5 → triệu tỷ, 6 → tỷ tỷ."""
    parts: list[str] = []
    if group_index % 3 == 1:
        parts.append("nghìn")
    elif group_index % 3 == 2:
        parts.append("triệu")
    parts += ["tỷ"] * (group_index // 3)
    return " ".join(parts)


def so_thanh_chu(n: int) -> str:
    """Số nguyên không âm → chữ tiếng Việt (vd: 1_250_000 → 'một triệu hai trăm năm mươi nghìn')."""
    if n < 0:
        raise ValueError("chỉ hỗ trợ số không âm")
    if n == 0:
        return "không"
    groups: list[int] = []
    while n > 0:
        groups.append(n % 1000)
        n //= 1000
    top = len(groups) - 1
    words: list[str] = []
    for i in range(top, -1, -1):
        if groups[i] == 0:
            continue
        words += _read_triple(groups[i], full=i != top)
        scale = _scale(i)
        if scale:
            words.append(scale)
    return " ".join(words)


def so_tien_bang_chu(n: int) -> str:
    """Viết hoa chữ đầu và thêm "đồng": 1_250_000 → "Một triệu hai trăm năm mươi nghìn đồng"."""
    return so_thanh_chu(n).capitalize() + " đồng"
