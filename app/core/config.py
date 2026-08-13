"""Cấu hình ánh xạ dữ liệu và tham số vận hành.

Sửa các hằng số ở đây là đủ để đổi quy tắc chuyển đổi, không cần chạm code khác.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- Upload ----
ALLOWED_EXTENSIONS = {".zip", ".rar"}
# Máy chủ chia sẻ (PythonAnywhere…) giới hạn cỡ request và dung lượng đĩa nhỏ hơn
# nhiều so với máy cá nhân — đặt biến môi trường MAX_UPLOAD_MB để hạ giới hạn.
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "1024")) * 1024 * 1024
# Dọn job cũ; trên máy chủ chia sẻ nên để ngắn cho đỡ tốn đĩa.
JOB_TTL_SECONDS = int(os.environ.get("JOB_TTL_HOURS", "6")) * 3600

# Bỏ qua rác hệ điều hành / file khoá của Excel
IGNORED_NAME_PREFIXES = ("~$", "._", ".")

# Tên tệp hồ sơ: "HS 91.xlsx", "HS91.xlsx", "hs  105.XLSX"
HOSO_FILENAME_PATTERN = r"^HS[\s._-]*(\d+)$"

# ---------------------------------------------------- Cột của tệp nguồn ----
# Khoá = norm_key(tiêu đề cột trong tệp "HS *.xlsx")
SOURCE_COLUMNS = {
    "so_ky_hieu": "SO KY HIEU VAN BAN",
    "ngay_thang": "NGAY THANG NAM VAN BAN",
    "trich_yeu": "TRICH YEU",
    "tac_gia": "TAC GIA VAN BAN",
    "tu_to": "TU TO",
    "den_to": "DEN TO",
    "loai": "LOAI",
    "duong_dan": "DUONG DAN",
    "do_mat": "DO MAT",
    "muc_do_tin_cay": "MUC DO TIN CAY",
    "tinh_trang_vat_ly": "TINH TRANG VAT LY",
    "so_trang": "SO TRANG",
}
REQUIRED_SOURCE_COLUMNS = ("so_ky_hieu", "trich_yeu", "tu_to", "den_to")

# --------------------------------------------------- Cột của tệp đầu ra ----
OUTPUT_HEADERS = [
    "Hồ sơ số",
    "STT",
    "Số, ký hiệu văn bản",
    "Ngày tháng năm văn bản",
    "Tác giả văn bản",
    "Tên loại và trích yếu nội dung văn bản",
    "Tờ số/ Trang số",
    "Ghi chú",
]
# Cột H rộng hơn bản mẫu vì nay chứa mức độ tin cậy ("Bản photocopy") chứ không rỗng.
OUTPUT_COL_WIDTHS = [6.29, 5.14, 11.57, 12.29, 11.29, 57.43, 9.57, 14.0]
# Căn lề từng cột đầu ra; cột Tác giả và Trích yếu căn trái cho dễ đọc.
OUTPUT_ALIGNMENTS = ["center", "center", "center", "center", "left", "left", "center", "center"]

# Tên sheet = tiền tố + đúng tên thư mục con trong tệp nén.
# Để trống tiền tố nghĩa là sheet mang y nguyên tên thư mục, ví dụ "QUE HIEP".
SHEET_NAME_PREFIX = ""
HEADER_ROW = 1
FIRST_DATA_ROW = 2
HEADER_ROW_HEIGHT = 49.5

FONT_NAME = "Times New Roman"
FONT_SIZE = 13

# ------------------------------------------------------- Quy tắc ánh xạ ----
# NGUYÊN TẮC: tệp đầu ra phản ánh trung thực tệp nguồn. Ô nguồn rỗng thì ô đầu ra
# cũng rỗng — chương trình không suy diễn hay điền thay giá trị thiếu. Các cảnh
# báo về dữ liệu thiếu chỉ hiển thị trên giao diện, không ghi vào tệp Excel.
# A (Hồ sơ số) chỉ ghi ở dòng đầu của mỗi block hồ sơ, các dòng sau để trống.
HO_SO_SO_FIRST_ROW_ONLY = True
# F (Tên loại và trích yếu) lấy nguyên cột TRÍCH YẾU của tệp nguồn.
TRICH_YEU_PREPEND_LOAI = False
# B (STT) hiển thị tối thiểu 2 chữ số: 1 -> "01". Giá trị lưu vẫn là số.
STT_NUMBER_FORMAT = "00"
# G (Tờ số/ Trang số) luôn ghi dạng "<từ tờ>-<đến tờ>", kể cả khi trùng số.
TO_SO_ALWAYS_RANGE = True
# Đệm 0 cho số tờ ở cột G: 1 -> "01". Đặt 0 để tắt đệm.
TO_SO_PAD_WIDTH = 2
# H (Ghi chú) lấy cột J "MỨC ĐỘ TIN CẬY" của tệp nguồn:
# Bản gốc / Bản chính / Bản photocopy / Bản sao. Ô nguồn rỗng -> ô đầu ra rỗng.
GHI_CHU_FROM_MUC_DO_TIN_CAY = True
