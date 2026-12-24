"""Sinh định danh giả kiểu Việt Nam: họ tên, CCCD, MST, SĐT, số tài khoản, địa chỉ, công ty.

Mọi giá trị đều giả và sinh từ một seed, nên chạy lại cùng seed ra đúng dữ liệu cũ.
Faker `vi_VN` chỉ dùng cho tên đường: tên người và địa chỉ đầy đủ của nó trộn tiếng Anh
và sai thứ tự họ tên, nên họ tên, phường, công ty dùng danh sách tự soạn dưới đây.
"""

from __future__ import annotations

import random
import unicodedata
from dataclasses import dataclass

from faker import Faker

LAST_NAMES = (
    "Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng",
    "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý",
)  # fmt: skip
MIDDLE_MALE = ("Văn", "Hữu", "Đức", "Minh", "Quốc", "Thanh", "Hoàng", "Công", "Gia")
MIDDLE_FEMALE = ("Thị", "Ngọc", "Thu", "Thanh", "Mỹ", "Bảo", "Kim", "Phương")
FIRST_MALE = (
    "An", "Bình", "Cường", "Dũng", "Hùng", "Khang", "Long", "Minh", "Nam", "Phúc",
    "Quang", "Sơn", "Tài", "Thắng", "Trung", "Tuấn", "Việt", "Khoa",
)  # fmt: skip
FIRST_FEMALE = (
    "Anh", "Chi", "Dung", "Hà", "Hạnh", "Hương", "Lan", "Linh", "Mai", "Ngân",
    "Nhung", "Phương", "Thảo", "Trang", "Uyên", "Vy", "Yến", "Hằng",
)  # fmt: skip

# Mã tỉnh 3 số đầu CCCD → tỉnh/thành và một số phường (địa giới 2 cấp sau 07/2025).
PROVINCES: dict[str, tuple[str, tuple[str, ...]]] = {
    "079": (
        "Thành phố Hồ Chí Minh",
        ("Phường Bến Thành", "Phường Sài Gòn", "Phường Tân Định", "Phường Gia Định",
         "Phường Bình Thạnh", "Phường Phú Nhuận", "Phường Gò Vấp", "Phường Hạnh Thông",
         "Phường Tân Bình", "Phường Xuân Hòa", "Phường Tân Thuận", "Phường Hiệp Bình"),
    ),
    "001": (
        "Thành phố Hà Nội",
        ("Phường Hoàn Kiếm", "Phường Ba Đình", "Phường Cầu Giấy", "Phường Thanh Xuân",
         "Phường Đống Đa", "Phường Hai Bà Trưng"),
    ),
    "048": ("Thành phố Đà Nẵng", ("Phường Hải Châu", "Phường Thanh Khê", "Phường Sơn Trà")),
    "031": ("Thành phố Hải Phòng", ("Phường Hồng Bàng", "Phường Lê Chân", "Phường Ngô Quyền")),
    "092": ("Thành phố Cần Thơ", ("Phường Ninh Kiều", "Phường Cái Khế", "Phường Tân An")),
}  # fmt: skip

MOBILE_PREFIXES = (
    "032", "033", "034", "035", "036", "037", "038", "039", "056", "058", "059",
    "070", "076", "077", "078", "079", "081", "082", "083", "084", "085", "086",
    "088", "089", "090", "091", "092", "093", "094", "096", "097", "098", "099",
)  # fmt: skip

BANKS = (
    "Ngân hàng TMCP Ngoại thương Việt Nam (Vietcombank)",
    "Ngân hàng TMCP Kỹ thương Việt Nam (Techcombank)",
    "Ngân hàng TMCP Á Châu (ACB)",
    "Ngân hàng TMCP Quân đội (MB)",
    "Ngân hàng TMCP Đầu tư và Phát triển Việt Nam (BIDV)",
    "Ngân hàng TMCP Việt Nam Thịnh Vượng (VPBank)",
    "Ngân hàng TMCP Sài Gòn Thương Tín (Sacombank)",
)

COMPANY_FORMS = ("Công ty TNHH", "Công ty Cổ phần")
COMPANY_SECTORS = (
    "Thương mại Dịch vụ", "Kỹ thuật", "Xây dựng", "Công nghệ", "Thực phẩm", "Nội thất",
    "Vận tải", "Thiết bị Văn phòng", "Giải pháp Số",
)  # fmt: skip
COMPANY_BRANDS = (
    "Minh Phát", "An Khang", "Hưng Thịnh", "Sao Việt", "Phú Gia", "Đại Nam", "Tân Tiến",
    "Hoàng Long", "Thiên Ân", "Bảo Châu", "Kim Ngân", "Trường Sơn", "Hải Đăng", "Nam Phong",
    "Vạn Lợi", "Gia Huy",
)  # fmt: skip
POSITIONS = ("Giám đốc", "Tổng Giám đốc", "Phó Giám đốc", "Giám đốc Điều hành")


def ascii_slug(text: str) -> str:
    """"Minh Phát" → "minhphat" (bỏ dấu, dùng cho email)."""
    text = text.replace("Đ", "D").replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    return "".join(c for c in stripped.lower() if c.isalnum())


@dataclass(frozen=True)
class Person:
    full_name: str
    honorific: str  # "Ông" / "Bà"
    female: bool
    birth_year: int


@dataclass(frozen=True)
class Phone:
    printed: str  # đúng như in trên giấy
    normalized: str  # 0xxxxxxxxx


@dataclass(frozen=True)
class Company:
    name: str
    brand: str
    tax_code: str
    province_code: str
    address: str


class VnFaker:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.faker = Faker("vi_VN")
        self.faker.seed_instance(seed)

    def person(self) -> Person:
        female = self.rng.random() < 0.5
        middle = MIDDLE_FEMALE if female else MIDDLE_MALE
        first = FIRST_FEMALE if female else FIRST_MALE
        name = f"{self.rng.choice(LAST_NAMES)} {self.rng.choice(middle)} {self.rng.choice(first)}"
        return Person(
            full_name=name,
            honorific="Bà" if female else "Ông",
            female=female,
            birth_year=self.rng.randint(1965, 2003),
        )

    def cccd(self, person: Person, province_code: str) -> str:
        """12 số: mã tỉnh (3) + giới tính/thế kỷ (1) + 2 số cuối năm sinh + 6 số ngẫu nhiên."""
        century_digit = (0 if person.birth_year < 2000 else 2) + (1 if person.female else 0)
        serial = self.rng.randint(0, 999_999)
        return f"{province_code}{century_digit}{person.birth_year % 100:02d}{serial:06d}"

    def tax_code(self, branch: bool = False) -> str:
        """MST 10 số (thêm -NNN nếu là chi nhánh). Không mô phỏng chữ số kiểm tra."""
        base = f"0{self.rng.randint(100_000_000, 999_999_999)}"
        return f"{base}-{self.rng.randint(1, 20):03d}" if branch else base

    def phone(self) -> Phone:
        digits = self.rng.choice(MOBILE_PREFIXES) + f"{self.rng.randint(0, 9_999_999):07d}"
        a, b, c = digits[:4], digits[4:7], digits[7:]
        style = self.rng.randrange(4)
        if style == 0:
            printed = digits
        elif style == 1:
            printed = f"{a} {b} {c}"
        elif style == 2:
            printed = f"{a}.{b}.{c}"
        else:
            printed = f"+84 {digits[1:4]} {b} {c}"
        return Phone(printed=printed, normalized=digits)

    def bank_account(self) -> tuple[str, str]:
        length = self.rng.randint(9, 14)
        account = str(self.rng.randint(1, 9)) + "".join(
            str(self.rng.randint(0, 9)) for _ in range(length - 1)
        )
        return account, self.rng.choice(BANKS)

    def address(self, province_code: str) -> str:
        city, wards = PROVINCES[province_code]
        number = self.rng.randint(1, 450)
        house = f"{number}/{self.rng.randint(1, 30)}" if self.rng.random() < 0.3 else str(number)
        return f"Số {house} {self.faker.street_name()}, {self.rng.choice(wards)}, {city}"

    def province_code(self) -> str:
        return self.rng.choice(tuple(PROVINCES))

    def company(self, exclude_brand: str | None = None) -> Company:
        brand = self.rng.choice([b for b in COMPANY_BRANDS if b != exclude_brand])
        name = f"{self.rng.choice(COMPANY_FORMS)} {self.rng.choice(COMPANY_SECTORS)} {brand}"
        province = self.province_code()
        return Company(
            name=name,
            brand=brand,
            tax_code=self.tax_code(branch=self.rng.random() < 0.15),
            province_code=province,
            address=self.address(province),
        )

    def company_email(self, company: Company) -> str:
        box = self.rng.choice(("ketoan", "info", "lienhe", "sales", "admin"))
        return f"{box}@{ascii_slug(company.brand)}.vn"

    def personal_email(self, person: Person) -> str:
        parts = person.full_name.split()
        local = ascii_slug(parts[-1]) + ascii_slug(parts[0]) + str(person.birth_year % 100)
        return f"{local}@{self.rng.choice(('gmail.com', 'yahoo.com', 'outlook.com'))}"
