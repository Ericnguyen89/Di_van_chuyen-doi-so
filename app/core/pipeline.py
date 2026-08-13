"""Điều phối toàn bộ quy trình: giải nén -> quét -> phân tích -> xuất Excel."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import archive, scanner
from .exporter import OutputBuilder
from .parser import parse_file
from .progress import Progress


@dataclass
class XaReport:
    folder: str                 # tên thư mục con, cũng là tên sheet đầu ra
    sheet_name: str = ""
    so_ho_so: int = 0
    so_van_ban: int = 0
    hoso_numbers: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass
class Report:
    backend: str
    root_name: str
    xa: list[XaReport] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    output_path: Path | None = None

    @property
    def total_hoso(self) -> int:
        return sum(x.so_ho_so for x in self.xa)

    @property
    def total_vanban(self) -> int:
        return sum(x.so_van_ban for x in self.xa)

    @property
    def total_errors(self) -> int:
        return sum(len(x.errors) for x in self.xa)


def build_from_scan(scan: scanner.ScanResult, report: Report, output_path: Path,
                    progress: Progress | None = None) -> Report:
    """Phân tích từng tệp hồ sơ rồi ghi ra Excel: mỗi thư mục con là một sheet."""
    builder = OutputBuilder()
    total_files = scan.total_files
    done_files = 0

    for group in scan.groups:
        xa = XaReport(folder=group.folder)
        rows = []
        for item in group.files:
            if progress:
                done_files += 1
                progress.step(
                    "parse",
                    f"{group.folder} — {item.path.name}",
                    ratio=done_files / total_files if total_files else 1.0,
                    current=done_files, total=total_files,
                )
            result = parse_file(item.path, item.so_ho_so)
            if result.error:
                xa.errors.append(f"{item.path.name}: {result.error}")
                continue
            rows.extend(result.rows)
            report.warnings.extend(result.warnings)
            xa.hoso_numbers.append(item.so_ho_so)

        rows.sort(key=lambda v: (v.so_ho_so, v.stt))
        ws = builder.sheet_for(group.folder)
        builder.write_rows(ws, rows)

        xa.sheet_name = ws.title
        xa.so_ho_so = len(xa.hoso_numbers)
        xa.so_van_ban = len(rows)
        report.xa.append(xa)
        if progress:
            progress.step("parse", f"Xong {group.folder}: {xa.so_ho_so} hồ sơ, "
                                   f"{xa.so_van_ban} văn bản",
                          ratio=done_files / total_files if total_files else 1.0,
                          current=done_files, total=total_files, log=True)

    if progress:
        progress.step("write", "Đang ghi tệp Excel…", ratio=0.3, log=True)
    report.output_path = builder.finalize(output_path)
    return report


def process_folder(folder: Path, output_path: Path,
                   progress: Progress | None = None) -> Report:
    """Chạy quy trình cho một thư mục đã giải nén sẵn."""
    if progress:
        progress.step("scan", "Đang quét thư mục…", ratio=0.2, log=True)
    scan = scanner.scan(folder)
    report = Report(backend="—", root_name=folder.name, skipped=scan.skipped)
    if not scan.groups:
        report.warnings.append("Không tìm thấy tệp nào theo mẫu 'HS <số>.xlsx'.")
        return report
    _log_scan(scan, progress)
    return build_from_scan(scan, report, output_path, progress)


def process_archive(archive_path: Path, workdir: Path, output_path: Path,
                    progress: Progress | None = None) -> Report:
    """Chạy trọn quy trình cho một tệp nén và ghi ra *output_path*."""
    if progress:
        progress.step("extract", "Đang giải nén tệp…", ratio=0.2, log=True)
    extracted = archive.extract(archive_path, workdir / "extracted")
    if progress:
        progress.step("extract", f"Đã giải nén {extracted.file_count} tệp "
                                 f"(bằng {extracted.backend})", ratio=1.0, log=True)
        progress.step("scan", "Đang quét thư mục…", ratio=0.2)

    scan = scanner.scan(extracted.root)
    report = Report(backend=extracted.backend, root_name=extracted.root.name,
                    skipped=scan.skipped)
    if not scan.groups:
        report.warnings.append(
            "Không tìm thấy tệp nào theo mẫu 'HS <số>.xlsx' trong tệp nén."
        )
        return report

    _log_scan(scan, progress)
    return build_from_scan(scan, report, output_path, progress)


def _log_scan(scan: scanner.ScanResult, progress: Progress | None) -> None:
    if not progress:
        return
    progress.step("scan", f"Tìm thấy {len(scan.groups)} thư mục con, "
                          f"{scan.total_files} tệp hồ sơ", ratio=1.0, log=True)
