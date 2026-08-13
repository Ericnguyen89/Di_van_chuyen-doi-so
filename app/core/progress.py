"""Theo dõi tiến độ xử lý để giao diện hiển thị realtime.

Pipeline gọi `Progress.step(...)` ở từng mốc; web app đọc `Progress.snapshot()`
qua endpoint JSON và vẽ lại thanh tiến trình.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

# Các giai đoạn và tỉ trọng phần trăm tương ứng.
STAGES = [
    ("upload", "Tải tệp lên", 0, 5),
    ("extract", "Giải nén", 5, 18),
    ("scan", "Quét thư mục", 18, 24),
    ("parse", "Phân tích hồ sơ", 24, 92),
    ("write", "Xuất tệp Excel", 92, 100),
]
STAGE_LABELS = {key: label for key, label, _, _ in STAGES}
STAGE_RANGE = {key: (lo, hi) for key, _, lo, hi in STAGES}
STAGE_ORDER = [key for key, _, _, _ in STAGES]


@dataclass
class Progress:
    """Trạng thái tiến độ dùng chung giữa luồng xử lý và luồng phục vụ HTTP."""

    stage: str = "upload"
    percent: float = 0.0
    message: str = "Đang chờ…"
    current: int = 0
    total: int = 0
    done: bool = False
    error: str | None = None
    log: list[str] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # ------------------------------------------------------------------ --
    def step(self, stage: str, message: str, ratio: float = 0.0,
             current: int = 0, total: int = 0, log: bool = False) -> None:
        """Cập nhật tiến độ. *ratio* (0..1) là tỉ lệ hoàn thành trong giai đoạn."""
        lo, hi = STAGE_RANGE.get(stage, (0, 100))
        with self._lock:
            self.stage = stage
            self.percent = round(lo + (hi - lo) * max(0.0, min(1.0, ratio)), 1)
            self.message = message
            self.current, self.total = current, total
            if log:
                self.log.append(message)

    def finish(self, message: str = "Hoàn tất") -> None:
        with self._lock:
            self.stage, self.percent, self.message, self.done = "done", 100.0, message, True
            self.log.append(message)

    def fail(self, error: str) -> None:
        with self._lock:
            self.error, self.done, self.message = error, True, error

    def snapshot(self) -> dict:
        """Bản chụp an toàn để trả về JSON."""
        with self._lock:
            return {
                "stage": self.stage,
                "stage_label": STAGE_LABELS.get(self.stage, "Hoàn tất"),
                "stage_index": STAGE_ORDER.index(self.stage) if self.stage in STAGE_ORDER else len(STAGE_ORDER),
                "percent": self.percent,
                "message": self.message,
                "current": self.current,
                "total": self.total,
                "done": self.done,
                "error": self.error,
                "log": list(self.log),
            }
