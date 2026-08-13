"""Mẫu tệp WSGI cho PythonAnywhere.

Cách dùng: mở tab **Web**, bấm vào đường dẫn tệp WSGI
(dạng /var/www/<tài_khoản>_pythonanywhere_com_wsgi.py), XOÁ HẾT nội dung có sẵn
rồi dán nội dung dưới đây vào. Không cần điền tên tài khoản — script tự dò.

Tệp này nằm trong repo chỉ để tiện sao chép; PythonAnywhere không tự đọc nó.
"""

import os
import sys

# --- 1. Tên thư mục dự án (kết quả của lệnh git clone) --------------------
PROJECT = "Di_van_chuyen-doi-so"

# --- 2. Tự dò thư mục app/ ------------------------------------------------
# Không hardcode tên tài khoản: trên PythonAnywhere tên tài khoản luôn viết
# thường và thường khác tên GitHub, hardcode sai là lỗi 500 khó đoán.
HOME = os.path.expanduser("~")
APP_DIR = os.path.join(HOME, PROJECT, "app")

if not os.path.isfile(os.path.join(APP_DIR, "app.py")):
    # Dò thêm vài vị trí hay gặp rồi báo lỗi rõ ràng thay vì để 500 trống trơn.
    for candidate in (
        os.path.join(HOME, PROJECT.lower(), "app"),
        os.path.join(HOME, "mysite", PROJECT, "app"),
    ):
        if os.path.isfile(os.path.join(candidate, "app.py")):
            APP_DIR = candidate
            break
    else:
        raise RuntimeError(
            f"Không tìm thấy app.py trong {APP_DIR}. "
            f"Nội dung thư mục nhà ({HOME}): {sorted(os.listdir(HOME))[:20]}. "
            f"Hãy sửa biến PROJECT trong tệp WSGI cho khớp tên thư mục đã clone."
        )

if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

# --- 3. Cấu hình cho môi trường máy chủ chia sẻ ---------------------------
# SECRET_KEY: sinh chuỗi ngẫu nhiên bằng
#   python3 -c "import secrets; print(secrets.token_hex(32))"
os.environ.setdefault("SECRET_KEY", "DAN_CHUOI_NGAU_NHIEN_CUA_BAN_VAO_DAY")
# Giới hạn cỡ tệp tải lên (MB) — để nhỏ hơn hạn mức đĩa của tài khoản.
os.environ.setdefault("MAX_UPLOAD_MB", "100")
# Dọn thư mục job cũ sau bao nhiêu giờ.
os.environ.setdefault("JOB_TTL_HOURS", "2")

# --- 4. Nạp ứng dụng ------------------------------------------------------
from app import app as application  # noqa: E402
