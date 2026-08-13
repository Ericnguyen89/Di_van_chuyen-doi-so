"""Quét thư mục sau giải nén: xác định tên xã (thư mục con) và số hồ sơ (tên tệp)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import HOSO_FILENAME_PATTERN, IGNORED_NAME_PREFIXES
from .textutil import norm_key

_HOSO_RE = re.compile(HOSO_FILENAME_PATTERN, re.IGNORECASE)


@dataclass
class HoSoFile:
    path: Path
    so_ho_so: int          # số hồ sơ lấy từ tên tệp "HS <số>.xlsx"
    xa_folder: str         # tên thư mục con gốc, ví dụ "QUE HIEP"


@dataclass
class XaGroup:
    folder: str                                  # tên thư mục con, dùng luôn làm tên sheet
    key: str                                     # khoá gộp không dấu, tránh tách sheet do khác hoa/thường
    files: list[HoSoFile] = field(default_factory=list)


@dataclass
class ScanResult:
    root: Path
    groups: list[XaGroup]
    skipped: list[str]                           # tệp bị bỏ qua kèm lý do

    @property
    def total_files(self) -> int:
        return sum(len(g.files) for g in self.groups)


def _is_ignored(path: Path) -> bool:
    return any(part.startswith(IGNORED_NAME_PREFIXES) or part == "__MACOSX"
               for part in path.relative_to(path.anchor).parts)


def parse_hoso_number(filename: str) -> int | None:
    """'HS 91.xlsx' -> 91. Trả None nếu tên tệp không đúng quy ước."""
    match = _HOSO_RE.match(Path(filename).stem.strip())
    return int(match.group(1)) if match else None


def scan(root: Path) -> ScanResult:
    """Duyệt *root*, gom các tệp 'HS <số>.xlsx' theo thư mục xã chứa chúng."""
    groups: dict[str, XaGroup] = {}
    skipped: list[str] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part.startswith(IGNORED_NAME_PREFIXES) or part == "__MACOSX" for part in rel.parts):
            continue
        if path.suffix.lower() not in (".xlsx", ".xlsm"):
            if path.suffix.lower() in (".xls", ".csv"):
                skipped.append(f"{rel} — định dạng {path.suffix} chưa hỗ trợ, hãy lưu lại thành .xlsx")
            continue

        so_ho_so = parse_hoso_number(path.name)
        if so_ho_so is None:
            skipped.append(f"{rel} — tên tệp không theo mẫu 'HS <số>.xlsx'")
            continue

        # Thư mục xã = thư mục cha trực tiếp của tệp hồ sơ.
        folder = rel.parts[-2] if len(rel.parts) >= 2 else root.name
        key = norm_key(folder)
        group = groups.get(key)
        if group is None:
            group = XaGroup(folder=folder, key=key)
            groups[key] = group
        group.files.append(HoSoFile(path=path, so_ho_so=so_ho_so, xa_folder=folder))

    for group in groups.values():
        group.files.sort(key=lambda f: (f.so_ho_so, f.path.name))

    ordered = sorted(groups.values(), key=lambda g: g.key)
    return ScanResult(root=root, groups=ordered, skipped=skipped)
