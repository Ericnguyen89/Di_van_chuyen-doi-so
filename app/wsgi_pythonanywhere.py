"""Mẫu tệp WSGI cho PythonAnywhere.

Cách dùng: mở tab **Web** trên PythonAnywhere, bấm vào đường dẫn tệp WSGI
(dạng /var/www/<tài_khoản>_pythonanywhere_com_wsgi.py), XOÁ HẾT nội dung có sẵn
rồi dán nội dung dưới đây vào, sửa USERNAME và PROJECT cho khớp.

Tệp này nằm trong repo chỉ để tiện sao chép — PythonAnywhere không tự đọc nó.
"""

import os
import sys

# --- 1. Sửa hai dòng này cho khớp tài khoản của bạn ------------------------
USERNAME = "Ericnguyen89"
PROJECT = "Di_van_chuyen-doi-so"

# --- 2. Cho Python thấy thư mục app/ --------------------------------------
APP_DIR = f"/home/{USERNAME}/{PROJECT}/app"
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
