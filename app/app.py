"""Web app chuyển đổi số hồ sơ lưu trữ.

Người dùng tải lên .zip/.rar chứa các thư mục xã, mỗi thư mục có các tệp
'HS <số>.xlsx'. App giải nén, phân tích và xuất một tệp Excel biên mục.

Việc xử lý chạy ở luồng nền; trình duyệt hỏi tiến độ qua /api/job/<id> nên người
dùng thấy được thanh tiến trình theo thời gian thực.

Chạy:  python app.py       ->  http://127.0.0.1:5000
"""

from __future__ import annotations

import logging
import os
import shutil
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request, send_file, url_for
)
from werkzeug.utils import secure_filename

from core.archive import ExtractError, available_rar_backends
from core.config import ALLOWED_EXTENSIONS, JOB_TTL_SECONDS, MAX_UPLOAD_BYTES
from core.pipeline import Report, process_archive
from core.progress import STAGES, Progress

BASE_DIR = Path(__file__).resolve().parent
JOBS_DIR = BASE_DIR / "jobs"
JOBS_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
# Khi triển khai thật phải đặt biến môi trường SECRET_KEY (dùng để ký cookie phiên).
app.secret_key = os.environ.get("SECRET_KEY") or "dev-only-khong-dung-cho-production"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@dataclass
class Job:
    """Một lần xử lý: trạng thái tiến độ + kết quả."""
    id: str
    source_name: str
    download_name: str
    workdir: Path
    created: float = field(default_factory=time.time)
    progress: Progress = field(default_factory=Progress)
    report: Report | None = None


_JOBS: dict[str, Job] = {}
_JOBS_LOCK = threading.Lock()


def cleanup_old_jobs() -> None:
    """Xoá thư mục job quá hạn để không phình ổ đĩa."""
    now = time.time()
    with _JOBS_LOCK:
        expired = [jid for jid, job in _JOBS.items() if now - job.created > JOB_TTL_SECONDS]
        for jid in expired:
            _JOBS.pop(jid, None)
    for path in JOBS_DIR.iterdir():
        try:
            if path.is_dir() and now - path.stat().st_mtime > JOB_TTL_SECONDS:
                shutil.rmtree(path, ignore_errors=True)
        except OSError:
            pass


def _run_job(job: Job, archive_path: Path, output_path: Path) -> None:
    """Chạy pipeline ở luồng nền, cập nhật tiến độ vào job.progress."""
    try:
        job.report = process_archive(archive_path, job.workdir, output_path, job.progress)
        report = job.report
        if report.output_path:
            job.progress.finish(
                f"Xong: {len(report.xa)} thư mục, {report.total_hoso} hồ sơ, "
                f"{report.total_vanban} văn bản"
            )
        else:
            job.progress.fail(report.warnings[0] if report.warnings
                              else "Không có dữ liệu nào để xuất.")
        app.logger.info("Job %s: %d xã, %d hồ sơ, %d văn bản", job.id,
                        len(report.xa), report.total_hoso, report.total_vanban)
    except ExtractError as exc:
        job.progress.fail(str(exc))
    except Exception:
        app.logger.error("Lỗi xử lý job %s\n%s", job.id, traceback.format_exc())
        job.progress.fail("Có lỗi không mong muốn khi xử lý tệp. Xem log máy chủ.")


# ------------------------------------------------------------------ routes --

@app.route("/", methods=["GET"])
def index():
    cleanup_old_jobs()
    return render_template(
        "index.html",
        max_mb=MAX_UPLOAD_BYTES // (1024 * 1024),
        rar_backends=available_rar_backends(),
        allowed=", ".join(sorted(ALLOWED_EXTENSIONS)),
    )


@app.route("/process", methods=["POST"])
def process():
    """Nhận tệp, tạo job và khởi động luồng xử lý nền."""
    file = request.files.get("archive")
    wants_json = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def bail(message: str):
        if wants_json:
            return jsonify(error=message), 400
        flash(message, "error")
        return redirect(url_for("index"))

    if not file or not file.filename:
        return bail("Chưa chọn tệp nén.")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        return bail(f"Chỉ nhận tệp {', '.join(sorted(ALLOWED_EXTENSIONS))} "
                    f"— bạn đã chọn '{suffix}'.")

    job_id = uuid.uuid4().hex[:12]
    workdir = JOBS_DIR / job_id
    workdir.mkdir(parents=True, exist_ok=True)

    saved_name = secure_filename(Path(file.filename).stem) or "upload"
    archive_path = workdir / f"{saved_name}{suffix}"
    file.save(archive_path)

    job = Job(id=job_id, source_name=file.filename,
              download_name=f"Bien muc - {saved_name}.xlsx", workdir=workdir)
    job.progress.step("upload", f"Đã nhận {archive_path.stat().st_size / 1048576:.1f} MB",
                      ratio=1.0, log=True)
    with _JOBS_LOCK:
        _JOBS[job_id] = job

    threading.Thread(
        target=_run_job, args=(job, archive_path, workdir / "output" / job.download_name),
        daemon=True, name=f"job-{job_id}",
    ).start()

    if wants_json:
        return jsonify(job_id=job_id, url=url_for("job_page", job_id=job_id))
    return redirect(url_for("job_page", job_id=job_id))


@app.route("/job/<job_id>")
def job_page(job_id: str):
    """Trang tiến trình; khi xong sẽ hiển thị luôn kết quả."""
    job = _get_job(job_id)
    snap = job.progress.snapshot()
    if snap["done"] and not snap["error"] and job.report:
        return render_template("result.html", job_id=job_id, report=job.report,
                               source_name=job.source_name,
                               download_name=job.download_name)
    return render_template("progress.html", job_id=job_id, job=job,
                           snapshot=snap, stages=STAGES)


@app.route("/api/job/<job_id>")
def job_status(job_id: str):
    """Tiến độ dạng JSON cho thanh progress bar."""
    job = _get_job(job_id)
    snap = job.progress.snapshot()
    if snap["done"] and not snap["error"]:
        snap["redirect"] = url_for("job_page", job_id=job_id)
    return jsonify(snap)


@app.route("/download/<job_id>")
def download(job_id: str):
    if not job_id.isalnum():
        abort(400)
    out_dir = JOBS_DIR / job_id / "output"
    files = sorted(out_dir.glob("*.xlsx")) if out_dir.is_dir() else []
    if not files:
        abort(404, "Tệp kết quả không còn tồn tại, vui lòng tải lên lại.")
    return send_file(files[0], as_attachment=True, download_name=files[0].name)


def _get_job(job_id: str) -> Job:
    if not job_id.isalnum():
        abort(400)
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
    if job is None:
        abort(404, "Phiên xử lý không còn tồn tại, vui lòng tải lên lại.")
    return job


@app.errorhandler(413)
def too_large(_):
    flash(f"Tệp vượt quá giới hạn {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.", "error")
    return redirect(url_for("index")), 302


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000, threaded=True)
