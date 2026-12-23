"""State theo stack: dataset đang chọn, lưu trong `tools/.state/<project>.env`.

State không commit. Stack dùng chung instance ghi dataset đã chọn bằng `switch` để mọi lệnh sau đều
gửi về cùng một dataset. Tools không ghi biến môi trường vào state: biến của stack chỉ đọc từ shell,
từ env file của stack và từ mặc định trong compose.
"""

import os
from pathlib import Path

from .ui import ToolError

TOOLS = Path(__file__).resolve().parent.parent
DATA_KEY = "E2E_DATA"


def path(project):
    base = Path(os.environ.get("E2E_STACK_STATE_DIR") or TOOLS / ".state")
    return base / ("%s.env" % project)


def load(project):
    """Trả tên dataset đang chọn. Dòng biến do phiên bản cũ ghi thì bỏ qua, chỉ đọc `E2E_DATA`."""
    dataset = ""
    file = path(project)
    if not file.is_file():
        return dataset
    for line in file.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key == DATA_KEY:
            dataset = value
    return dataset


def save(project, dataset=""):
    file = path(project)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# State của tools/stack. Không commit; xoá file này để quay về mặc định."]
        if dataset:
            lines.append("%s=%s" % (DATA_KEY, dataset))
        file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as e:
        raise ToolError("Không ghi được state `%s`: %s" % (file, e))


def parse_pairs(pairs):
    """`KEY=VALUE` → dict. `KEY=` (giá trị rỗng) nghĩa là gỡ biến đó."""
    result = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not key or key == DATA_KEY or "\n" in value:
            raise ToolError("Định dạng sai `%s`: viết KEY=VALUE." % pair, 2)
        result[key] = value
    return result
