# Chuyển đổi số hồ sơ lưu trữ

Web app nhận tệp nén `.zip` / `.rar` chứa hồ sơ lưu trữ, phân tích và xuất một
tệp Excel biên mục theo đúng định dạng `Mẫu output.xlsx`.

## Cài đặt & chạy

```bash
cd app
pip install -r requirements.txt
python app.py            # http://127.0.0.1:5000
```

Chạy bằng dòng lệnh (không cần web):

```bash
python cli.py "../BM UBND QSTrung.rar" -o "Bien muc.xlsx"
python cli.py ../BM -o "Bien muc.xlsx" -v      # thư mục đã giải nén sẵn
```

> Chương trình không dùng tệp mẫu nào làm khuôn. Workbook đầu ra được dựng mới
> hoàn toàn mỗi lần chạy, sheet và bố cục cột sinh ra từ dữ liệu đầu vào cùng các
> hằng số `OUTPUT_*` trong [core/config.py](core/config.py).

### Đọc tệp RAR

Python không đọc được RAR nên app dùng công cụ ngoài, thử lần lượt:
`bsdtar` (có sẵn trên macOS) → `unar` → `unrar` → `rarfile` → `py7zr`.
Nếu máy chưa có công cụ nào, cài thêm: `brew install unar`.
Trang chủ hiển thị danh sách backend đang khả dụng.

## Cấu trúc đầu vào

```
BM/                     ← thư mục lớn
├── QUE HIEP/           ← thư mục con = tên xã  → sheet "QUE HIEP"
│   ├── HS 40.xlsx      ← số hồ sơ = 40
│   └── HS 128.xlsx
├── QUE MY/                                    → sheet "QUE MY"
└── QUE THUAN/                                 → sheet "QUE THUAN"
```

**Sheet lấy động theo thư mục.** Mỗi thư mục con sinh ra một sheet mang đúng tên
thư mục đó, giữ nguyên dấu và kiểu chữ (`Quế Mỹ` → sheet `Quế Mỹ`). Số lượng xã
không giới hạn và không cần khai báo trước.

Các trường hợp đã xử lý:

- Tệp không đúng mẫu `HS <số>.xlsx` bị bỏ qua và liệt kê trong báo cáo.
- Tệp tạm của Excel (`~$...`), `.DS_Store`, `__MACOSX` được loại tự động.
- Lớp thư mục bọc rỗng được bỏ qua để tìm đúng "thư mục lớn".
- Tên thư mục dài hơn 31 ký tự (giới hạn của Excel) bị cắt bớt; nếu cắt xong bị
  trùng nhau thì thêm hậu tố ` (2)`, ` (3)`…
- Ký tự Excel cấm trong tên sheet (`[ ] : * ? / \`) được loại bỏ.
- Hai thư mục chỉ khác nhau ở dấu hoặc hoa/thường (`QUE MY` và `Quế Mỹ`) được gộp
  vào cùng một sheet, lấy tên thư mục gặp trước.

## Ánh xạ trường dữ liệu

| Cột đầu ra | Nguồn |
|---|---|
| A. Hồ sơ số | Số trong tên tệp `HS <số>.xlsx`, chỉ ghi ở dòng đầu mỗi block hồ sơ |
| B. STT | Đánh lại từ 1 trong mỗi hồ sơ, hiển thị 2 chữ số (`01`) |
| C. Số, ký hiệu văn bản | `SỐ, KÝ HIỆU VĂN BẢN` |
| D. Ngày tháng năm văn bản | `NGÀY THÁNG NĂM VĂN BẢN`, chuẩn hoá `dd/mm/yyyy` |
| E. Tác giả văn bản | `TÁC GIẢ VĂN BẢN` |
| F. Tên loại và trích yếu nội dung văn bản | `TRÍCH YẾU` |
| G. Tờ số/ Trang số | `TỪ TỜ` – `ĐẾN TỜ`, dạng 2 chữ số `01-02` |
| H. Ghi chú | Cột J `MỨC ĐỘ TIN CẬY`: Bản gốc / Bản chính / Bản photocopy / Bản sao |

### Nguyên tắc trung thực với tệp nguồn

Tệp Excel đầu ra chỉ chứa dữ liệu có thật trong tệp nguồn. **Ô nguồn rỗng thì ô
đầu ra cũng rỗng** — chương trình không suy diễn hay điền thay giá trị thiếu:

- Cột G thiếu cả `TỪ TỜ` lẫn `ĐẾN TỜ` → để rỗng; thiếu một trong hai → chỉ ghi số
  thực có (ví dụ `01`), không nhân đôi số còn lại thành `01-01`.
- Cột H không có `MỨC ĐỘ TIN CẬY` → để rỗng.

Cảnh báo về dữ liệu thiếu **chỉ hiển thị trên giao diện web** (và bằng `-v` ở CLI),
không bao giờ được ghi vào tệp Excel.

Các cột nguồn còn lại (`LOẠI`, `ĐƯỜNG DẪN`, `ĐỘ MẬT`, `TÌNH TRẠNG VẬT LÝ`,
`SỐ TRANG`) vẫn được đọc: `ĐƯỜNG DẪN` dùng để đối chiếu số hồ sơ và suy ra năm;
các cột khác sẵn sàng cho nhu cầu sau.

## Đổi quy tắc chuyển đổi

Toàn bộ quy tắc nằm trong [core/config.py](core/config.py):

| Hằng số | Ý nghĩa |
|---|---|
| `HO_SO_SO_FIRST_ROW_ONLY` | `False` để lặp lại số hồ sơ trên mọi dòng của block |
| `TRICH_YEU_PREPEND_LOAI` | `True` để ghép `LOẠI` + `TRÍCH YẾU` vào cột F |
| `STT_NUMBER_FORMAT` | Định dạng hiển thị cột B, mặc định `00` (2 chữ số) |
| `TO_SO_ALWAYS_RANGE` | `False` để ghi `14` thay vì `14-14` khi trùng số |
| `TO_SO_PAD_WIDTH` | Số chữ số đệm 0 cho cột G, đặt `0` để tắt |
| `GHI_CHU_FROM_MUC_DO_TIN_CAY` | `False` để cột H bỏ trống hoàn toàn |
| `SHEET_NAME_PREFIX` | Tiền tố tên sheet, mặc định rỗng (sheet = đúng tên thư mục) |
| `OUTPUT_HEADERS` / `OUTPUT_COL_WIDTHS` / `OUTPUT_ALIGNMENTS` | Tiêu đề, độ rộng, căn lề từng cột |
| `SOURCE_COLUMNS` | Tên cột của tệp nguồn (so khớp không dấu, không phân biệt hoa thường) |
| `MAX_UPLOAD_BYTES` | Giới hạn dung lượng tải lên |

## Kiến trúc

| Tệp | Vai trò |
|---|---|
| [app.py](app.py) | Web app Flask: upload, xử lý, tải kết quả |
| [cli.py](cli.py) | Chạy pipeline từ dòng lệnh |
| [core/archive.py](core/archive.py) | Giải nén zip/rar, chống zip-slip, sửa mojibake tên tệp |
| [core/scanner.py](core/scanner.py) | Xác định tên xã và số hồ sơ |
| [core/parser.py](core/parser.py) | Đọc tệp hồ sơ, chuẩn hoá từng trường |
| [core/exporter.py](core/exporter.py) | Dựng workbook, mỗi thư mục con một sheet |
| [core/pipeline.py](core/pipeline.py) | Điều phối và tổng hợp báo cáo |

## Lưu ý vận hành

- Mỗi lần tải lên tạo một thư mục trong `jobs/`, tự xoá sau 6 giờ
  (`JOB_TTL_HOURS`).
- `python app.py` là server phát triển, chỉ dùng để thử trên máy.
- **Trạng thái job nằm trong RAM của tiến trình.** Vì vậy phải chạy **một
  process duy nhất**, ví dụ `gunicorn -w 1 --threads 8 -t 600 app:app`. Nhiều
  worker sẽ khiến request hỏi tiến độ rơi vào worker không giữ job đó và báo 404.

### Biến môi trường

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `SECRET_KEY` | *(chuỗi dev)* | Khoá ký cookie phiên. **Bắt buộc đặt khi chạy thật.** |
| `MAX_UPLOAD_MB` | `1024` | Giới hạn cỡ tệp tải lên |
| `JOB_TTL_HOURS` | `6` | Bao lâu thì xoá thư mục job cũ |

## Triển khai lên PythonAnywhere

### 1. Tạo tài khoản và lấy mã nguồn

Đăng ký tại [pythonanywhere.com](https://www.pythonanywhere.com), mở tab
**Consoles → Bash**:

```bash
git clone https://github.com/Ericnguyen89/Di_van_chuyen-doi-so.git
cd Di_van_chuyen-doi-so
```

### 2. Kiểm tra máy chủ có đọc được RAR không

Đây là điểm dễ vướng nhất — PythonAnywhere không cho `sudo` nên không tự cài
được công cụ hệ thống:

```bash
which bsdtar unar unrar 7z
```

- **Có kết quả** → RAR dùng được bình thường.
- **Không có gì** → chỉ dùng được **.zip**. App vẫn chạy tốt vì ZIP được giải nén
  bằng thư viện chuẩn của Python; trang chủ sẽ tự hiện cảnh báo nhắc người dùng
  nén thành .zip. Nếu bắt buộc phải nhận RAR, gửi yêu cầu cho support
  PythonAnywhere cài `unar`.

### 3. Tạo virtualenv và cài thư viện

```bash
mkvirtualenv bienmuc --python=python3.10
pip install Flask openpyxl rarfile
```

Ghi lại đường dẫn virtualenv để điền ở bước sau: `/home/<tài_khoản>/.virtualenvs/bienmuc`

### 4. Tạo web app

Tab **Web → Add a new web app**:

1. Chọn **Manual configuration** (đừng chọn "Flask" — nó tạo sẵn app mẫu đè lên).
2. Chọn Python **3.10** trở lên.

### 5. Cấu hình 3 mục trong tab Web

| Mục | Giá trị |
|---|---|
| **Source code** | `/home/<tài_khoản>/Di_van_chuyen-doi-so/app` |
| **Virtualenv** | `/home/<tài_khoản>/.virtualenvs/bienmuc` |
| **Static files** | URL `/static/` → Directory `/home/<tài_khoản>/Di_van_chuyen-doi-so/app/static/` |

### 6. Sửa tệp WSGI

Bấm vào đường dẫn tệp WSGI trong tab Web (dạng
`/var/www/<tài_khoản>_pythonanywhere_com_wsgi.py`), **xoá hết** nội dung có sẵn
rồi dán nội dung của [wsgi_pythonanywhere.py](wsgi_pythonanywhere.py), sửa
`USERNAME`, `PROJECT` và `SECRET_KEY` cho khớp.

Sinh `SECRET_KEY` ngẫu nhiên:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 7. Chạy

Bấm nút **Reload** màu xanh trong tab Web, mở
`https://<tài_khoản>.pythonanywhere.com`.

### Giới hạn cần biết

- **Dung lượng đĩa** tài khoản free khá nhỏ (xem tab Files). Tệp nén + thư mục
  giải nén + tệp kết quả đều nằm trong `app/jobs/`, nên đặt `MAX_UPLOAD_MB` vừa
  phải và `JOB_TTL_HOURS` ngắn.
- **Cỡ request** bị máy chủ giới hạn, tệp quá lớn sẽ bị chặn trước khi tới app.
  Hãy thử với tệp thật để biết ngưỡng chấp nhận được.
- **Tài khoản free** chỉ chạy một worker — đúng như app yêu cầu — nhưng web app
  bị tự tắt sau 3 tháng nếu không bấm gia hạn trong tab Web.
- Nếu worker bị khởi động lại giữa chừng, job đang chạy sẽ mất và người dùng cần
  tải lên lại.

### Gặp lỗi "Internal Server Error"?

**Bước 1 — chạy script chẩn đoán** trong Bash console:

```bash
cd ~/Di_van_chuyen-doi-so/app && python3 check_deploy.py
```

Script kiểm tra phiên bản Python, thư viện, cấu trúc tệp, khả năng import app,
quyền ghi, dung lượng đĩa, công cụ giải nén và biến môi trường; in ra ĐẠT/LỖI
từng mục kèm cách khắc phục.

**Bước 2 — đọc Error log.** Tab **Web** → mục **Log files** → **Error log**.
Traceback nằm ở cuối tệp, cho biết chính xác dòng nào hỏng.

Các nguyên nhân hay gặp:

| Triệu chứng trong log | Nguyên nhân | Cách sửa |
|---|---|---|
| `ModuleNotFoundError: No module named 'app'` | Sai đường dẫn trong tệp WSGI | Kiểm tra biến `PROJECT` khớp tên thư mục đã clone |
| `ModuleNotFoundError: No module named 'flask'` | Chưa điền virtualenv ở tab Web | Điền `/home/<tài_khoản>/.virtualenvs/bienmuc` |
| `RuntimeError: Không tìm thấy app.py trong…` | Tên thư mục dự án khác | Log in ra sẵn danh sách thư mục nhà, sửa `PROJECT` cho khớp |
| Trang hiện nhưng mất định dạng | Chưa khai báo Static files | Thêm `/static/` → `…/app/static/` ở tab Web |

Sửa xong nhớ bấm **Reload** ở tab Web.

### Cập nhật code về sau

```bash
cd ~/Di_van_chuyen-doi-so && git pull
```

rồi bấm **Reload** ở tab Web.
