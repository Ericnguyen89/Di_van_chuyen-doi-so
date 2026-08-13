"""Chạy pipeline từ dòng lệnh, không cần mở web.

    python cli.py "BM UBND QSTrung.rar" -o "Bien muc.xlsx"
    python cli.py ./BM -o "Bien muc.xlsx"        # truyền thẳng thư mục đã giải nén
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from core.pipeline import process_archive, process_folder


def main() -> int:
    ap = argparse.ArgumentParser(description="Xuất biên mục hồ sơ lưu trữ ra Excel")
    ap.add_argument("input", help="Tệp .zip/.rar hoặc thư mục đã giải nén")
    ap.add_argument("-o", "--output", default="Bien muc.xlsx", help="Tệp Excel đầu ra")
    ap.add_argument("-v", "--verbose", action="store_true", help="In toàn bộ cảnh báo")
    args = ap.parse_args()

    src = Path(args.input).expanduser().resolve()
    out = Path(args.output).expanduser().resolve()

    if not src.exists():
        print(f"Không tìm thấy: {src}", file=sys.stderr)
        return 1

    if src.is_dir():
        report = process_folder(src, out)
    else:
        with tempfile.TemporaryDirectory(prefix="bienmuc-") as tmp:
            report = process_archive(src, Path(tmp), out)

    print(f"Thư mục lớn : {report.root_name}  (giải nén: {report.backend})")
    for xa in report.xa:
        rng = f"HS {min(xa.hoso_numbers)}–{max(xa.hoso_numbers)}" if xa.hoso_numbers else "—"
        print(f"  • {xa.folder:<20} sheet '{xa.sheet_name}'  "
              f"{xa.so_ho_so:>4} hồ sơ  {xa.so_van_ban:>5} văn bản  ({rng})")
        for err in xa.errors:
            print(f"      [LỖI] {err}")
    print(f"Tổng        : {report.total_hoso} hồ sơ / {report.total_vanban} văn bản")
    print(f"Cảnh báo    : {len(report.warnings)}")
    if args.verbose:
        for w in report.warnings:
            print(f"      - {w}")
    for s in report.skipped:
        print(f"  [BỎ QUA] {s}")
    print(f"Đã ghi      : {report.output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
