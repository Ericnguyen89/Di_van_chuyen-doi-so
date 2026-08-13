"""Ghi dữ liệu đã trích xuất ra tệp Excel biên mục.

Workbook được dựng mới hoàn toàn, không dùng tệp mẫu nào làm khuôn. Mỗi thư mục
con trong tệp nén sinh ra một sheet mang **đúng tên thư mục đó** (thư mục
`QUE HIEP` -> sheet `QUE HIEP`), nên số lượng và tên xã hoàn toàn động theo tệp
người dùng tải lên. Bố cục cột và định dạng lấy từ các hằng số trong `config.py`.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from .config import (
    FIRST_DATA_ROW,
    FONT_NAME,
    FONT_SIZE,
    HEADER_ROW,
    HEADER_ROW_HEIGHT,
    HO_SO_SO_FIRST_ROW_ONLY,
    OUTPUT_ALIGNMENTS,
    OUTPUT_COL_WIDTHS,
    OUTPUT_HEADERS,
    SHEET_NAME_PREFIX,
    STT_NUMBER_FORMAT,
)

_THIN = Side(style="thin")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_INVALID_SHEET_CHARS = set(r"[]:*?/\\")
_MAX_SHEET_TITLE = 31


def safe_sheet_title(name: str, taken: set[str]) -> str:
    """Tên sheet hợp lệ cho Excel: bỏ ký tự cấm, tối đa 31 ký tự, không trùng."""
    title = "".join(ch for ch in str(name) if ch not in _INVALID_SHEET_CHARS)
    title = " ".join(title.split())[:_MAX_SHEET_TITLE].strip() or "Sheet"
    base, n = title, 2
    while title.casefold() in taken:
        suffix = f" ({n})"
        title = base[: _MAX_SHEET_TITLE - len(suffix)].strip() + suffix
        n += 1
    taken.add(title.casefold())
    return title


class OutputBuilder:
    """Dựng workbook đầu ra: một sheet cho mỗi thư mục con (xã)."""

    def __init__(self):
        self.wb = openpyxl.Workbook()
        # Bỏ sheet mặc định, chỉ giữ các sheet do dữ liệu sinh ra.
        self.wb.remove(self.wb.active)
        self._taken: set[str] = set()

    # ------------------------------------------------------------------ --
    def sheet_for(self, folder_name: str):
        """Tạo sheet mới mang đúng tên thư mục con và dựng sẵn hàng tiêu đề."""
        ws = self.wb.create_sheet(
            safe_sheet_title(SHEET_NAME_PREFIX + folder_name, self._taken)
        )
        self._write_headers(ws)
        return ws

    @staticmethod
    def _write_headers(ws) -> None:
        for idx, header in enumerate(OUTPUT_HEADERS, start=1):
            cell = ws.cell(HEADER_ROW, idx, header)
            cell.font = Font(name=FONT_NAME, size=FONT_SIZE, bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = _BORDER
        for idx, width in enumerate(OUTPUT_COL_WIDTHS, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = width
        ws.row_dimensions[HEADER_ROW].height = HEADER_ROW_HEIGHT
        ws.freeze_panes = ws.cell(FIRST_DATA_ROW, 1)

    # ------------------------------------------------------------------ --
    def write_rows(self, ws, rows) -> None:
        """Đổ danh sách VanBan vào sheet, bắt đầu từ dòng 2.

        Cột A chỉ ghi số hồ sơ ở dòng đầu của mỗi block, các dòng còn lại
        trong cùng hồ sơ để trống (rows đã được sắp theo hồ sơ rồi STT).
        """
        previous_ho_so = None
        for offset, item in enumerate(rows):
            r = FIRST_DATA_ROW + offset
            is_block_start = item.so_ho_so != previous_ho_so
            previous_ho_so = item.so_ho_so
            values = [
                str(item.so_ho_so) if (is_block_start or not HO_SO_SO_FIRST_ROW_ONLY) else "",
                item.stt,
                item.so_ky_hieu,
                item.ngay_thang,
                item.tac_gia,
                item.ten_loai_trich_yeu,
                item.to_so,
                item.ghi_chu,
            ]
            for idx, value in enumerate(values, start=1):
                cell = ws.cell(r, idx, value if value != "" else None)
                cell.font = Font(name=FONT_NAME, size=FONT_SIZE)
                cell.alignment = Alignment(
                    horizontal=OUTPUT_ALIGNMENTS[idx - 1], vertical="center", wrap_text=True
                )
                cell.border = _BORDER
                # Cột B là số thật, hiển thị 2 chữ số ("01"); các cột còn lại là text.
                cell.number_format = STT_NUMBER_FORMAT if idx == 2 else "@"

    # ------------------------------------------------------------------ --
    def finalize(self, out_path: Path) -> Path:
        """Lưu workbook. Nếu không có xã nào, vẫn xuất một sheet rỗng có tiêu đề."""
        if not self.wb.worksheets:
            self._write_headers(self.wb.create_sheet(safe_sheet_title("Bien muc", self._taken)))
        self.wb.active = 0
        out_path.parent.mkdir(parents=True, exist_ok=True)
        self.wb.save(out_path)
        return out_path
