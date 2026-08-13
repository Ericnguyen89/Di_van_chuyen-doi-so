"""Chẩn đoán môi trường triển khai — chạy trên máy chủ để tìm nguyên nhân lỗi 500.

    cd ~/Di_van_chuyen-doi-so/app && python3 check_deploy.py

In ra từng hạng mục kèm ĐẠT/LỖI. Chép nguyên kết quả gửi lại nếu cần hỗ trợ.
"""

import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
problems: list[str] = []


def check(label: str, ok: bool, detail: str = "", fix: str = "") -> bool:
    print(f"  [{'ĐẠT ' if ok else 'LỖI'}] {label}" + (f" — {detail}" if detail else ""))
    if not ok:
        problems.append(f"{label}: {fix or detail}")
    return ok


print("=" * 70)
print("CHẨN ĐOÁN TRIỂN KHAI — Chuyển đổi số hồ sơ lưu trữ")
print("=" * 70)

print("\n1. Môi trường Python")
v = sys.version_info
check(f"Python {v.major}.{v.minor}.{v.micro}", v >= (3, 8),
      fix="Cần Python 3.8 trở lên")
print(f"       thực thi : {sys.executable}")
print(f"       thư mục  : {HERE}")
print(f"       thư mục nhà: {os.path.expanduser('~')}")
in_venv = sys.prefix != sys.base_prefix
check("Đang chạy trong virtualenv", in_venv,
      "" if in_venv else "đang dùng Python hệ thống",
      "Trên PythonAnywhere phải điền đường dẫn virtualenv ở tab Web")

print("\n2. Thư viện bắt buộc")
for mod, pip_name in (("flask", "Flask"), ("openpyxl", "openpyxl")):
    try:
        __import__(mod)
        from importlib.metadata import version
        check(f"{pip_name} {version(pip_name)}", True)
    except ImportError as e:
        check(pip_name, False, str(e), f"pip install {pip_name}")

print("\n3. Cấu trúc tệp")
for rel in ("app.py", "core/__init__.py", "core/config.py", "core/pipeline.py",
            "templates/index.html", "templates/progress.html",
            "templates/result.html", "static/style.css"):
    p = HERE / rel
    check(rel, p.is_file(), "" if p.is_file() else "không tồn tại",
          "Chạy lại `git pull` trong thư mục dự án")

print("\n4. Nạp ứng dụng")
sys.path.insert(0, str(HERE))
try:
    from app import app as application
    routes = sorted(r.rule for r in application.url_map.iter_rules())
    check("import app thành công", True, f"{len(routes)} route")
    for r in routes:
        print(f"         {r}")
except Exception as exc:
    check("import app", False, f"{type(exc).__name__}: {exc}",
          "Xem traceback đầy đủ bên dưới")
    import traceback
    traceback.print_exc()
    application = None

print("\n5. Quyền ghi thư mục jobs/")
jobs = HERE / "jobs"
try:
    jobs.mkdir(exist_ok=True)
    probe = jobs / ".ghi_thu"
    probe.write_text("x")
    probe.unlink()
    check("Ghi được vào jobs/", True, str(jobs))
except Exception as exc:
    check("Ghi được vào jobs/", False, str(exc),
          "Cấp quyền ghi cho thư mục app/jobs/")

print("\n6. Dung lượng đĩa còn trống")
try:
    usage = shutil.disk_usage(HERE)
    free_mb = usage.free // 1048576
    check(f"Còn trống {free_mb} MB", free_mb > 200,
          fix="Hạ MAX_UPLOAD_MB hoặc xoá bớt tệp trong tab Files")
except Exception as exc:
    print(f"  [ ?  ] không đọc được: {exc}")

print("\n7. Công cụ giải nén")
tools = {t: shutil.which(t) for t in ("bsdtar", "tar", "unar", "unrar", "7z")}
for name, path in tools.items():
    print(f"       {name:<7} {path or '(không có)'}")
try:
    from core.archive import available_rar_backends
    backends = available_rar_backends()
except Exception as exc:
    backends = []
    print(f"       không kiểm tra được: {exc}")
if backends:
    print(f"  [ĐẠT ] Đọc được RAR bằng: {', '.join(backends)}")
else:
    print("  [ CHÚ Ý ] Máy chủ không có công cụ đọc RAR.")
    print("            App vẫn chạy tốt với tệp .zip (dùng thư viện chuẩn Python).")
    print("            Người dùng cần nén thư mục thành .zip thay vì .rar.")

print("\n8. Biến môi trường")
key = os.environ.get("SECRET_KEY", "")
check("SECRET_KEY", bool(key) and "DAN_CHUOI" not in key,
      f"đã đặt, {len(key)} ký tự" if key else "chưa đặt (bình thường khi chạy trên máy cá nhân)",
      "Đặt SECRET_KEY trong tệp WSGI (chạy: python3 -c \"import secrets; print(secrets.token_hex(32))\")")
print(f"       MAX_UPLOAD_MB = {os.environ.get('MAX_UPLOAD_MB', '1024 (mặc định)')}")
print(f"       JOB_TTL_HOURS = {os.environ.get('JOB_TTL_HOURS', '6 (mặc định)')}")

print("\n" + "=" * 70)
if problems:
    print(f"CÓ {len(problems)} VẤN ĐỀ CẦN XỬ LÝ:")
    for i, p in enumerate(problems, 1):
        print(f"  {i}. {p}")
else:
    print("TẤT CẢ ĐẠT — nếu web vẫn lỗi 500 thì nguyên nhân nằm ở tệp WSGI hoặc")
    print("cấu hình tab Web. Mở Error log ở tab Web và xem dòng traceback cuối.")
print("=" * 70)
sys.exit(1 if problems else 0)
