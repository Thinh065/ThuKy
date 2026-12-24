"""Bộ phát hiện 7 loại PII tiếng Việt: TEN, CCCD, SDT, MST, STK, EMAIL, DIACHI.

Kết hợp nhận diện neo ngữ cảnh giấy tờ văn phòng Việt (cả PDF sạch lẫn văn bản OCR bị sai dấu)
với regex độc lập và lan truyền lặp lại trong cùng văn bản, xử lý cả ngắt dòng PDF.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from pii_guard.types import PiiKind, PiiMatch

_VN_UPPER = (
    "A-ZĂÂĐÊÔƠƯÀẢÃÁẠẰẲẴẮẶẦẨẪẤẬÈẺẼÉẸỀỂỄẾỆÌỈĨÍỊ"
    "ÒỎÕÓỌỒỔỖỐỘỜỞỠỚỢÙỦŨÚỤỪỬỮỨỰỲỶỸÝỴ"
    "ĀĒĪŌŪÅÇÑÏÖÜ"
)
_VN_LOWER = (
    "a-zăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíị"
    "òỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
    "āēīōūåçñïöü"
)
_VN_LETTER = _VN_UPPER + _VN_LOWER
_TITLE_WORD = rf"[{_VN_UPPER}][{_VN_LOWER}]+"

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_MST_CTX_RE = re.compile(
    r"(?:m[aãàáạả]\s+s[oốóòọỏō]\s+thu[eếéèẹẻ]|mst)\s*[:.]?\s*(\d{10}(?:-\d{3})?)\b",
    re.IGNORECASE,
)
_MST_BRANCH_RE = re.compile(r"\b(\d{10}-\d{3})\b")

_CCCD_CTX_RE = re.compile(
    r"(?:s[oốóòọỏō]\s+)?(?:cccd|cmnd|c[aă]n\s+c[uư][oơớóò]c(?:\s+c[oô]ng\s+d[aâ]n)?|"
    r"th[eẻ]\s+c[aă]n\s+c[uư][oơớóò]c)\s*[:.]?\s*(\d{9}|\d{12})\b",
    re.IGNORECASE,
)
_CCCD_BARE_RE = re.compile(r"\b(0(?:0[1-9]|[1-8]\d|9[0-6])[0-9]\d{8})\b")

_STK_CTX_RE = re.compile(
    r"(?:s[oốóòọỏō]\s+t[aàá]i\s+kho[aảåàá]n|stk|t[aàá]i\s+kho[aảåàá]n(?:\s+s[oốóò])?)"
    r"\s*[:.]?\s*(\d{8,16})\b",
    re.IGNORECASE,
)
_STK_BANK_RE = re.compile(
    r"\b(\d{8,16})\s+(?:t[aạ]i\s+)?(?:ng[aâ]n\s+h[aà]ng|vietcombank|techcombank|acb\b|mb\b|"
    r"bidv|vpbank|sacombank|vietinbank|agribank|tpbank|hdbank|shb|ocb|vib|msb|eximbank)",
    re.IGNORECASE,
)

_SDT_CTX_RE = re.compile(
    r"(?:[dđ]i[eệếéè]?n\s+tho[aạ]i|s[dđ]t|s[oốóò]\s+[dđ]t|hotline|tel|mobile)\s*[:.]?\s*"
    r"((?:\+84|84|0)(?:[\s.-]?\d){8,10})\b",
    re.IGNORECASE,
)
_SDT_INTL_RE = re.compile(
    r"(\+84[\s.-]?(?:3[2-9]|5[25689]|7[06-9]|8[1-9]|9[0-9]|2\d)(?:[\s.-]?\d){7,8})\b"
)
_SDT_LOCAL_RE = re.compile(
    r"\b(0(?:3[2-9]|5[25689]|7[06-9]|8[1-9]|9[0-9])[\s.-]?\d{3}[\s.-]?\d{3,4})\b"
)

_ADDR_LABEL_RE = re.compile(
    r"[dđ][iị]a\s+ch[iỉíì](?:\s+(?:tr[uụ]\s+s[oở]|li[eê]n\s+h[eệ]|giao\s+h[aà]ng|"
    r"th[uư][oờ]ng\s+tr[uú]))?\s*[:.]\s*",
    re.IGNORECASE,
)
_ADDR_INLINE_STOP_RE = re.compile(
    r"\s{2,}(?:[dđ]i[eệế]?n\s+tho[aạ]i|s[dđ]t|email|mst|m[aã]\s+s[oốó]\s+thu[eếé]|"
    r"s[oốó]\s+t[aà]i\s+kho[aảå]n)\b",
    re.IGNORECASE,
)
_FIELD_START_RE = re.compile(
    r"^(?:m[aã]\s+s[oốó]\s+thu[eếé]|mst|[dđ]i[eệế]?n\s+tho[aạ]i|s[dđ]t|email|"
    r"[dđ][aạ]i\s+di[eệê]?n|s[oốó]\s+cccd|cccd|s[oốó]\s+t[aà]i\s+kho[aảå]n|stk|"
    r"h[iì]nh\s+th[uứú]c|t[eê]n\s+[dđ][oơ]n\s+v[iị]|h[oọ](?:\s+v[aà])?\s+t[eê]n|"
    r"[dđ][oơ]n\s+v[iị]|b[eê]n\s+[ab]\b|[dđ]i[eề]u\s+\d|stt\b|c[oộ]?ng\s+ti[eềè]n|"
    r"thu[eếé]\s+su[aấá]t|t[oổô]ng\s+ti[eềè]n|s[oốó]\s+ti[eềè]n|ng[uư][oờò]i\s+|"
    r"hai\s+b[eê]n|k[yý]\s+hi[eệ]?u|ng[aà]y\s+\d|ch[uứú]c\s+v[uụ]|h[oợ]p\s+[dđ][oồô]ng)",
    re.IGNORECASE,
)
_ADDR_COMPLETE_END_RE = re.compile(
    r"(?:th[aà]nh\s+ph[oốó]\s+h[oồô]\s+ch[ií]\s+minh|th[aà]nh\s+ph[oốó]\s+h[aà]\s+n[oộô]i|"
    r"th[aà]nh\s+ph[oốó]\s+[dđ][aà]\s+n[aăẵ]?ng|th[aà]nh\s+ph[oốó]\s+h[aả]i\s+ph[oò]ng|"
    r"th[aà]nh\s+ph[oốó]\s+c[aầà]n\s+th[oơ]|t[iỉ]nh\s+[" + _VN_LETTER + r"\s]{2,30})$",
    re.IGNORECASE,
)
_ADDR_CONT_HINT_RE = re.compile(
    r"(?:ph[uư]r?[oờò]ng|x[aã]|th[iị]\s+tr[aấ]n|qu[aậ]n|huy[eệ]n|th[aà]nh\s+ph[oốó]|"
    r"t[iỉ]nh|tp\.|h[oồô]\s+ch[ií]\s+minh|h[aà]\s+n[oộô]i|[dđ][aà]\s+n[aă]?ng|"
    r"h[aả]i\s+ph[oò]ng|c[aầà]n\s+th[oơ])",
    re.IGNORECASE,
)
_ADDR_BARE_RE = re.compile(
    r"\b(S[oốó]\s+\d+(?:/\d+)?\s+[^,\n]{2,60},\s*(?:Ph[uư]r?[oờò]ng|X[aã]|Th[iị]\s+tr[aấ]n)"
    r"\s+[^,\n]{2,50},\s*(?:(?:Qu[aậ]n|Huy[eệ]n|Th[iị]\s+x[aã])\s+[^,\n]{2,40},\s*)?"
    r"(?:Th[aà]nh\s+ph[oốó]|TP\.?|T[iỉ]nh)\s+[^\n.;]{2,40})",
    re.IGNORECASE,
)

_TEN_LABEL_RE = re.compile(
    r"(?:"
    r"h[oọ](?:\s+v[aà])?\s+t[eê]n(?:\s+ng[uư][oờò]i\s+mua\s+h[aà]ng|"
    r"\s+ng[uư][oờò]i\s+b[aá]n|\s+kh[aá]ch\s+h[aà]ng)?|"
    r"(?:ng[uư][oờò]i\s+)?[dđ][aạ]i\s+di[eệê]?n(?:\s+b[eê]n\s+[ab])?(?:\s*\([^)]*\))?|"
    r"ng[uư][oờò]i\s+(?:b[aá]n\s+h[aà]ng|mua\s+h[aà]ng|l[aậ]p\s+bi[eể]u|giao|nh[aậ]n)"
    r"(?:\s*\([^)]*\))?"
    r")\s*[:.]\s*(?:(?:[oô]ng|b[aà])\s+)?",
    re.IGNORECASE,
)
_HONORIFIC_RE = re.compile(r"\b(?:Ông|Ong|Bà)\s+")
_TITLE_WORD_RE = re.compile(rf"^{_TITLE_WORD}$")

_TEN_STOP_WORDS = frozenset(
    {
        "chức",
        "chuc",
        "vụ",
        "vu",
        "số",
        "so",
        "cccd",
        "cmnd",
        "điện",
        "thoại",
        "email",
        "địa",
        "chỉ",
        "mã",
        "tại",
        "ngày",
        "tháng",
        "năm",
        "ty",
        "tnhh",
        "diện",
        "bên",
        "giám",
        "đốc",
        "tổng",
        "phó",
        "ngân",
        "hàng",
        "hợp",
        "đồng",
        "mst",
    }
)


@dataclass(frozen=True)
class _Candidate:
    priority: int
    kind: PiiKind
    start: int
    end: int
    value: str


def _valid_vn_phone(raw: str) -> bool:
    digits = "".join(c for c in raw if c.isdigit())
    if digits.startswith("84"):
        digits = "0" + digits[2:]
    return len(digits) in (10, 11) and digits.startswith("0")


def _extract_name_span(text: str, start: int) -> tuple[int, int, str] | None:
    """Đọc 2–5 từ họ tên tiếng Việt viết hoa đầu chữ bắt đầu tại `start`."""
    pos = start
    length = len(text)
    words: list[tuple[int, int, str]] = []

    while pos < length and len(words) < 5:
        if words:
            sep_start = pos
            while pos < length and text[pos] in " \t":
                pos += 1
            if pos == sep_start or (pos - sep_start) >= 2:
                break
        word_start = pos
        while pos < length and (text[pos].isalpha() or text[pos] == "'"):
            pos += 1
        word = text[word_start:pos]
        if not word:
            break
        if word.casefold() in _TEN_STOP_WORDS or not _TITLE_WORD_RE.match(word):
            break
        # Chặn cụm "Công ty" / "Đại diện" nhưng vẫn giữ tên đệm "Công" (vd: Bùi Công Dũng).
        lookahead = text[pos : pos + 8].lstrip(" \t").casefold()
        if (word.casefold() == "công" and lookahead.startswith("ty")) or (
            word.casefold() == "đại" and lookahead.startswith("diện")
        ):
            break
        words.append((word_start, pos, word))

    if len(words) < 2:
        return None
    span_start = words[0][0]
    span_end = words[-1][1]
    return span_start, span_end, text[span_start:span_end]


def _extract_addresses(text: str) -> list[_Candidate]:
    out: list[_Candidate] = []
    for m in _ADDR_LABEL_RE.finditer(text):
        val_start = m.end()
        line_end = text.find("\n", val_start)
        if line_end == -1:
            line_end = len(text)

        segment = text[val_start:line_end]
        inline_stop = _ADDR_INLINE_STOP_RE.search(segment)
        if inline_stop:
            val_end = val_start + inline_stop.start()
        else:
            val_end = line_end
            # Gộp tối đa 2 dòng bị `pypdf` ngắt giữa địa chỉ dài.
            cursor = line_end
            for _ in range(2):
                if cursor >= len(text):
                    break
                cur_val = text[val_start:val_end].strip()
                if _ADDR_COMPLETE_END_RE.search(cur_val):
                    break
                next_start = cursor + 1
                next_end = text.find("\n", next_start)
                if next_end == -1:
                    next_end = len(text)
                next_line = text[next_start:next_end].strip()
                if not next_line or _FIELD_START_RE.match(next_line):
                    break
                if len(next_line) > 85:
                    break
                if not (_ADDR_CONT_HINT_RE.search(next_line) or cur_val.endswith(",")):
                    break
                next_inline = _ADDR_INLINE_STOP_RE.search(text[next_start:next_end])
                if next_inline:
                    val_end = next_start + next_inline.start()
                    break
                val_end = next_end
                cursor = next_end

        raw_val = text[val_start:val_end]
        trimmed = raw_val.rstrip(" \t\r\n;.")
        if len(trimmed) >= 6:
            out.append(_Candidate(20, "DIACHI", val_start, val_start + len(trimmed), trimmed))
    return out


def _resolve_overlaps(candidates: list[_Candidate]) -> list[_Candidate]:
    ordered = sorted(candidates, key=lambda c: (c.priority, -(c.end - c.start), c.start))
    chosen: list[_Candidate] = []
    for cand in ordered:
        if any(not (cand.end <= ex.start or cand.start >= ex.end) for ex in chosen):
            continue
        chosen.append(cand)
    return sorted(chosen, key=lambda c: c.start)


def _is_boundary(text: str, start: int, end: int) -> bool:
    before_ok = start == 0 or not text[start - 1].isalnum()
    after_ok = end == len(text) or not text[end].isalnum()
    return before_ok and after_ok


def _propagate_repeats(text: str, resolved: list[_Candidate]) -> list[_Candidate]:
    """Che mọi lần xuất hiện lặp lại của các giá trị PII đã tìm thấy (vd: dòng chữ ký cuối)."""
    extra: list[_Candidate] = []
    seen_values: dict[str, PiiKind] = {}
    for c in resolved:
        clean = re.sub(r"\s+", " ", c.value.strip())
        if len(clean) >= 4 and clean not in seen_values:
            seen_values[clean] = c.kind

    for clean, kind in seen_values.items():
        parts = [re.escape(p) for p in clean.split(" ")]
        pattern = re.compile(r"\s+".join(parts))
        for m in pattern.finditer(text):
            if _is_boundary(text, m.start(), m.end()):
                extra.append(_Candidate(40, kind, m.start(), m.end(), m.group(0)))

    return _resolve_overlaps([*resolved, *extra])


def detect_pii(text: str) -> list[PiiMatch]:
    """Phát hiện toàn bộ PII trong văn bản (khuyến nghị truyền chuỗi đã chuẩn hóa NFC)."""
    nfc = unicodedata.normalize("NFC", text)
    candidates: list[_Candidate] = []

    for m in _EMAIL_RE.finditer(nfc):
        candidates.append(_Candidate(10, "EMAIL", m.start(), m.end(), m.group(0)))

    for m in _MST_CTX_RE.finditer(nfc):
        candidates.append(_Candidate(15, "MST", m.start(1), m.end(1), m.group(1)))

    for m in _CCCD_CTX_RE.finditer(nfc):
        candidates.append(_Candidate(15, "CCCD", m.start(1), m.end(1), m.group(1)))

    for m in _STK_CTX_RE.finditer(nfc):
        candidates.append(_Candidate(15, "STK", m.start(1), m.end(1), m.group(1)))

    for m in _STK_BANK_RE.finditer(nfc):
        candidates.append(_Candidate(16, "STK", m.start(1), m.end(1), m.group(1)))

    for m in _SDT_CTX_RE.finditer(nfc):
        val = m.group(1).strip()
        if _valid_vn_phone(val):
            candidates.append(_Candidate(18, "SDT", m.start(1), m.start(1) + len(val), val))

    candidates.extend(_extract_addresses(nfc))

    for m in _TEN_LABEL_RE.finditer(nfc):
        span = _extract_name_span(nfc, m.end())
        if span is not None:
            candidates.append(_Candidate(20, "TEN", span[0], span[1], span[2]))

    for m in _HONORIFIC_RE.finditer(nfc):
        span = _extract_name_span(nfc, m.end())
        if span is not None:
            candidates.append(_Candidate(22, "TEN", span[0], span[1], span[2]))

    for m in _MST_BRANCH_RE.finditer(nfc):
        candidates.append(_Candidate(30, "MST", m.start(1), m.end(1), m.group(1)))

    for m in _CCCD_BARE_RE.finditer(nfc):
        candidates.append(_Candidate(30, "CCCD", m.start(1), m.end(1), m.group(1)))

    for m in _SDT_INTL_RE.finditer(nfc):
        val = m.group(1).strip()
        if _valid_vn_phone(val):
            candidates.append(_Candidate(30, "SDT", m.start(1), m.start(1) + len(val), val))

    for m in _SDT_LOCAL_RE.finditer(nfc):
        val = m.group(1).strip()
        if _valid_vn_phone(val):
            candidates.append(_Candidate(32, "SDT", m.start(1), m.start(1) + len(val), val))

    for m in _ADDR_BARE_RE.finditer(nfc):
        val = m.group(1).rstrip(" \t\r\n;.")
        candidates.append(_Candidate(32, "DIACHI", m.start(1), m.start(1) + len(val), val))

    primary = _resolve_overlaps(candidates)
    final = _propagate_repeats(nfc, primary)
    return [PiiMatch(kind=c.kind, value=c.value, start=c.start, end=c.end) for c in final]
