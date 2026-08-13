"""Tiện ích xử lý chuỗi tiếng Việt dùng chung cho toàn bộ pipeline."""

import re
import unicodedata

_D_MAP = str.maketrans({"đ": "d", "Đ": "D"})


def strip_accents(text: str) -> str:
    """Bỏ dấu tiếng Việt: 'Quế Hiệp' -> 'Que Hiep'."""
    if not text:
        return ""
    text = text.translate(_D_MAP)
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def norm_key(text: str) -> str:
    """Khoá so khớp: bỏ dấu, bỏ ký tự thừa, gộp khoảng trắng, viết hoa."""
    plain = strip_accents(str(text or ""))
    plain = re.sub(r"[^0-9A-Za-z]+", " ", plain)
    return " ".join(plain.split()).upper()


def clean_cell(value) -> str:
    """Chuẩn hoá giá trị ô về chuỗi: bỏ khoảng trắng thừa, ký tự xuống dòng lạ."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).replace("\xa0", " ").replace("_x000D_", "")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def to_int(value):
    """Ép về số nguyên nếu được, ngược lại trả None."""
    text = clean_cell(value)
    if not text:
        return None
    match = re.search(r"-?\d+", text.replace(".", "").replace(",", ""))
    return int(match.group()) if match else None
