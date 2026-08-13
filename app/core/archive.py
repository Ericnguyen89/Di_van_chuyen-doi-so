"""Giải nén tệp .zip / .rar do người dùng tải lên.

RAR không có thư viện chuẩn trong Python nên dùng lần lượt các backend ngoài:
bsdtar (libarchive, có sẵn trên macOS) -> unar -> unrar -> rarfile -> py7zr.
ZIP dùng zipfile của Python kèm xử lý mojibake tên tệp tiếng Việt.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path


class ExtractError(Exception):
    """Không giải nén được tệp nén."""


@dataclass
class ExtractResult:
    root: Path          # thư mục gốc thực sự chứa dữ liệu
    backend: str        # tên backend đã dùng
    file_count: int


# --------------------------------------------------------------- helpers ----

def _safe_join(dest: Path, name: str) -> Path:
    """Chống zip-slip: đường dẫn giải nén phải nằm trong thư mục đích."""
    target = (dest / name).resolve()
    if not str(target).startswith(str(dest.resolve()) + os.sep) and target != dest.resolve():
        raise ExtractError(f"Tên tệp không hợp lệ trong tệp nén: {name}")
    return target


def _fix_zip_name(info: zipfile.ZipInfo) -> str:
    """Sửa tên tệp tiếng Việt bị hỏng khi zip không bật cờ UTF-8."""
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode("cp437", errors="replace")
    for encoding in ("utf-8", "cp1258", "cp1252"):
        try:
            decoded = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "�" not in decoded:
            return decoded
    return info.filename


def _which(*names: str) -> str | None:
    for name in names:
        path = shutil.which(name)
        if path:
            return path
    return None


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if proc.returncode != 0:
        raise ExtractError((proc.stderr or proc.stdout or "").strip()[:500])


# -------------------------------------------------------------- backends ----

def _extract_zip_python(archive: Path, dest: Path) -> str:
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = _fix_zip_name(info)
            target = _safe_join(dest, name)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    return "zipfile"


def _extract_bsdtar(archive: Path, dest: Path) -> str:
    exe = _which("bsdtar", "tar")
    if not exe:
        raise ExtractError("Không tìm thấy bsdtar")
    _run([exe, "-xf", str(archive), "-C", str(dest)])
    return "bsdtar"


def _extract_unar(archive: Path, dest: Path) -> str:
    exe = _which("unar")
    if not exe:
        raise ExtractError("Không tìm thấy unar")
    _run([exe, "-quiet", "-force-overwrite", "-no-directory", "-output-directory", str(dest), str(archive)])
    return "unar"


def _extract_unrar(archive: Path, dest: Path) -> str:
    exe = _which("unrar", "rar")
    if not exe:
        raise ExtractError("Không tìm thấy unrar")
    _run([exe, "x", "-y", "-idq", str(archive), str(dest) + os.sep])
    return "unrar"


def _extract_rarfile(archive: Path, dest: Path) -> str:
    try:
        import rarfile  # type: ignore
    except ImportError as exc:  # pragma: no cover - phụ thuộc tuỳ chọn
        raise ExtractError("Chưa cài thư viện rarfile") from exc
    with rarfile.RarFile(str(archive)) as rf:
        rf.extractall(str(dest))
    return "rarfile"


def _extract_py7zr(archive: Path, dest: Path) -> str:
    try:
        import py7zr  # type: ignore
    except ImportError as exc:  # pragma: no cover - phụ thuộc tuỳ chọn
        raise ExtractError("Chưa cài thư viện py7zr") from exc
    with py7zr.SevenZipFile(str(archive), mode="r") as zf:
        zf.extractall(path=str(dest))
    return "py7zr"


BACKENDS = {
    ".zip": (_extract_zip_python, _extract_bsdtar, _extract_unar),
    ".rar": (_extract_bsdtar, _extract_unar, _extract_unrar, _extract_rarfile, _extract_py7zr),
}


# ------------------------------------------------------------------ API -----

def available_rar_backends() -> list[str]:
    """Danh sách backend RAR đang dùng được — hiển thị trên trang chủ."""
    found = []
    if _which("bsdtar", "tar"):
        found.append("bsdtar")
    if _which("unar"):
        found.append("unar")
    if _which("unrar", "rar"):
        found.append("unrar")
    for module, label in (("rarfile", "rarfile"), ("py7zr", "py7zr")):
        try:
            __import__(module)
            found.append(label)
        except ImportError:
            pass
    return found


def find_content_root(dest: Path) -> Path:
    """Bỏ qua các lớp thư mục bọc rỗng để lấy đúng 'thư mục lớn' bên trong."""
    current = dest
    for _ in range(10):
        entries = [e for e in current.iterdir() if not e.name.startswith((".", "__MACOSX"))]
        dirs = [e for e in entries if e.is_dir()]
        files = [e for e in entries if e.is_file()]
        if len(dirs) == 1 and not files:
            current = dirs[0]
            continue
        break
    return current


def extract(archive: Path, dest: Path) -> ExtractResult:
    """Giải nén *archive* vào *dest*, thử lần lượt các backend cho tới khi thành công."""
    suffix = archive.suffix.lower()
    backends = BACKENDS.get(suffix)
    if not backends:
        raise ExtractError(f"Định dạng không hỗ trợ: {suffix}")

    dest.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    for backend in backends:
        try:
            name = backend(archive, dest)
        except ExtractError as exc:
            errors.append(f"{backend.__name__}: {exc}")
            continue
        except Exception as exc:  # backend lỗi bất thường -> thử cái kế tiếp
            errors.append(f"{backend.__name__}: {exc}")
            continue

        count = sum(1 for _ in dest.rglob("*") if _.is_file())
        if count == 0:
            errors.append(f"{backend.__name__}: giải nén ra 0 tệp")
            continue
        return ExtractResult(root=find_content_root(dest), backend=name, file_count=count)

    hint = ""
    if suffix == ".rar":
        hint = " Gợi ý: cài công cụ đọc RAR bằng `brew install unar` (hoặc `pip install rarfile`)."
    raise ExtractError("Không giải nén được tệp." + hint + " Chi tiết: " + " | ".join(errors))
