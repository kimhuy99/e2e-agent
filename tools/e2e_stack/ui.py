"""In ra terminal: tiếng Việt, không màu khi output không phải TTY."""

import re
import sys
import time

TTY = sys.stdout.isatty()
SECRET = re.compile(r"token|secret|pass(word|wd)?|pwd|api[_-]?key|private|credential|cookie|jwt|bearer", re.I)


class ToolError(Exception):
    """Lỗi dành cho người dùng. `code` là mã thoát: 1 thất bại, 2 sai cách dùng, 3 thiếu tiền điều kiện."""

    def __init__(self, message, code=3, hint=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.hint = hint


def paint(code, text):
    return "\033[%sm%s\033[0m" % (code, text) if TTY else text


def emit(text=""):
    print(text, flush=True)


def heading(text):
    emit("\n" + paint("1", text))


def item(text):
    emit("  " + text)


def row(tag, mark, detail=""):
    """Một dòng kết quả: `OK   db   healthy`."""
    emit("%s %-13s %s" % (mark, tag, detail))


def ok(tag, detail=""):
    row(tag, paint("32", "OK  "), detail)


def bad(tag, detail=""):
    row(tag, paint("31", "FAIL"), detail)


def note(tag, detail=""):
    row(tag, paint("2", "INFO"), detail)


def warn(text):
    emit("%s %s" % (paint("33", "WARN"), text))


def doing(text):
    emit("%s %s" % (paint("36", "→"), text))


def looks_secret(name):
    return bool(SECRET.search(name or ""))


def mask(value, name="", force=False):
    """Che giá trị nhạy cảm (token, mật khẩu, khoá…) trước khi in."""
    if value is None:
        return "<không có>"
    if force or looks_secret(name):
        return "<đã đặt>" if value != "" else "<trống>"
    return value


def confirm(question, assume_yes):
    """Hỏi trước khi đổi cấu hình stack. Không có terminal thì bắt buộc --yes."""
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        raise ToolError("Lệnh này đổi cấu hình stack: thêm --yes khi chạy không có terminal.", 2)
    return input("%s [y/N] " % question).strip().lower() in ("y", "yes")


def since(t0):
    """Thời gian đã trôi kể từ `t0`, viết gọn."""
    s = time.time() - t0
    if s < 60:
        return "%.1fs" % s
    return "%dm %02ds" % (s // 60, s % 60)


def first_line(text, limit=160):
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return line if len(line) <= limit else line[: limit - 1] + "…"
