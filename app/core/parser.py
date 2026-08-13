"""Đọc từng tệp 'HS <số>.xlsx' và trích các trường theo yêu cầu của tệp mẫu output."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

from .config import (
    GHI_CHU_FROM_MUC_DO_TIN_CAY,
    REQUIRED_SOURCE_COLUMNS,
    SOURCE_COLUMNS,
    TO_SO_ALWAYS_RANGE,
    TO_SO_PAD_WIDTH,
    TRICH_YEU_PREPEND_LOAI,
)
from .textutil import clean_cell, norm_key, to_int

# Mã đường dẫn hồ sơ: H47.42.19.2021.91.1 -> phông.mục.năm.hồ sơ.số văn bản
_DUONG_DAN_RE = re.compile(r"^(?P<prefix>.+)\.(?P<nam>\d{4})\.(?P<hoso>\d+)\.(?P<stt>\d+)$")


@dataclass
class VanBan:
    """Một văn bản = một dòng của tệp đầu ra."""
    so_ho_so: int
    stt: int
    so_ky_hieu: str
    ngay_thang: str
    tac_gia: str
    ten_loai_trich_yeu: str
    to_so: str
    ghi_chu: str
    nam: str = ""
    duong_dan: str = ""


@dataclass
class FileResult:
    path: Path
    so_ho_so: int
    rows: list[VanBan] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None


def _map_header(ws) -> dict[str, int]:
    """Ánh xạ tên trường -> chỉ số cột (1-based) dựa trên hàng tiêu đề."""
    header_cells = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
    by_key = {}
    for idx, value in enumerate(header_cells, start=1):
        key = norm_key(value)
        if key and key not in by_key:
            by_key[key] = idx
    return {field: by_key[header] for field, header in SOURCE_COLUMNS.items() if header in by_key}


def _format_date(value) -> str:
    """Chuẩn hoá ngày về 'dd/mm/yyyy'; giữ nguyên chuỗi nếu không nhận dạng được."""
    if value is None:
        return ""
    if isinstance(value, (dt.datetime, dt.date)):
        return value.strftime("%d/%m/%Y")
    text = clean_cell(value)
    if not text:
        return ""
    match = re.match(r"^(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{2,4})$", text)
    if match:
        day, month, year = match.groups()
        if len(year) == 2:
            year = "20" + year
        return f"{int(day):02d}/{int(month):02d}/{year}"
    return text


def _year_of(date_text: str, duong_dan: str) -> str:
    match = re.search(r"(\d{4})$", date_text)
    if match:
        return match.group(1)
    match = _DUONG_DAN_RE.match(duong_dan)
    return match.group("nam") if match else ""


def _to_so(tu_to, den_to, warnings: list[str], label: str) -> str:
    """Cột 'Tờ số/ Trang số' — ghép '<từ tờ>-<đến tờ>'.

    Chỉ dùng số thực có trong nguồn: thiếu cả hai thì trả rỗng, thiếu một thì ghi
    đúng số còn lại chứ không suy diễn số bị thiếu.
    """
    start, end = to_int(tu_to), to_int(den_to)
    if start is None:
        warnings.append(f"{label}: thiếu 'TỪ TỜ'")
    if end is None:
        warnings.append(f"{label}: thiếu 'ĐẾN TỜ'")
    if start is None and end is None:
        return ""

    pad = f"0{TO_SO_PAD_WIDTH}d" if TO_SO_PAD_WIDTH > 0 else "d"
    if start is None or end is None:
        return format(start if start is not None else end, pad)
    if not TO_SO_ALWAYS_RANGE and start == end:
        return format(start, pad)
    return f"{format(start, pad)}-{format(end, pad)}"


def _ten_loai_trich_yeu(loai: str, trich_yeu: str) -> str:
    """Cột F. Mặc định lấy nguyên cột TRÍCH YẾU của tệp nguồn."""
    if not TRICH_YEU_PREPEND_LOAI:
        return trich_yeu
    if not loai:
        return trich_yeu
    if norm_key(trich_yeu).startswith(norm_key(loai)):
        return trich_yeu
    return f"{loai} {trich_yeu}".strip()


def _ghi_chu(warnings: list[str], muc_do_tin_cay: str, label: str) -> str:
    """Cột H: mức độ tin cậy (Bản gốc/Bản chính/Bản photocopy/Bản sao).

    Ô nguồn rỗng thì ô đầu ra rỗng; cảnh báo chỉ đi ra giao diện, không ghi vào tệp.
    """
    if not GHI_CHU_FROM_MUC_DO_TIN_CAY:
        return ""
    if not muc_do_tin_cay:
        warnings.append(f"{label}: thiếu mức độ tin cậy")
    return muc_do_tin_cay


def parse_file(path: Path, so_ho_so: int) -> FileResult:
    """Đọc một tệp hồ sơ, trả về danh sách văn bản đã chuẩn hoá."""
    result = FileResult(path=path, so_ho_so=so_ho_so)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        result.error = f"Không mở được tệp: {exc}"
        return result

    try:
        ws = wb.worksheets[0]
        cols = _map_header(ws)
        missing = [SOURCE_COLUMNS[f] for f in REQUIRED_SOURCE_COLUMNS if f not in cols]
        if missing:
            result.error = "Thiếu cột bắt buộc: " + ", ".join(missing)
            return result

        def cell(row, field):
            idx = cols.get(field)
            return row[idx - 1] if idx and idx <= len(row) else None

        stt = 0
        for excel_row, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if all(v in (None, "") for v in row):
                continue

            so_ky_hieu = clean_cell(cell(row, "so_ky_hieu"))
            trich_yeu = clean_cell(cell(row, "trich_yeu"))
            loai = clean_cell(cell(row, "loai"))
            # Dòng chỉ có vài ô rác, không phải văn bản thật.
            if not so_ky_hieu and not trich_yeu:
                continue

            stt += 1
            label = f"HS {so_ho_so} dòng {excel_row}"
            warnings: list[str] = []

            if not so_ky_hieu:
                warnings.append(f"{label}: thiếu số, ký hiệu văn bản")
            if not trich_yeu:
                warnings.append(f"{label}: thiếu trích yếu")

            ngay = _format_date(cell(row, "ngay_thang"))
            if not ngay:
                warnings.append(f"{label}: thiếu ngày tháng năm văn bản")

            tac_gia = clean_cell(cell(row, "tac_gia"))
            if not tac_gia:
                warnings.append(f"{label}: thiếu tác giả văn bản")

            to_so = _to_so(cell(row, "tu_to"), cell(row, "den_to"), warnings, label)
            duong_dan = clean_cell(cell(row, "duong_dan"))

            # Đối chiếu số hồ sơ trong mã đường dẫn với số hồ sơ ở tên tệp.
            match = _DUONG_DAN_RE.match(duong_dan)
            if match and int(match.group("hoso")) != so_ho_so:
                warnings.append(
                    f"{label}: đường dẫn '{duong_dan}' không khớp số hồ sơ {so_ho_so}"
                )

            result.rows.append(VanBan(
                so_ho_so=so_ho_so,
                stt=stt,
                so_ky_hieu=so_ky_hieu,
                ngay_thang=ngay,
                tac_gia=tac_gia,
                ten_loai_trich_yeu=_ten_loai_trich_yeu(loai, trich_yeu),
                to_so=to_so,
                ghi_chu=_ghi_chu(warnings, clean_cell(cell(row, "muc_do_tin_cay")), label),
                nam=_year_of(ngay, duong_dan),
                duong_dan=duong_dan,
            ))
            result.warnings.extend(warnings)

        if not result.rows:
            result.warnings.append(f"HS {so_ho_so}: tệp không có dòng dữ liệu nào")
    finally:
        wb.close()

    return result
