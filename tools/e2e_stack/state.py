"""State theo stack: dataset đang chọn và biến ghi đè, lưu trong `tools/.state/<project>.env`.

State không commit. Nó ghi lựa chọn đã chốt (`switch`, `--env`, `--variant`) để mọi lệnh sau
dùng cùng một cấu hình, thay vì phụ thuộc biến export tình cờ trong shell.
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
    """Trả (biến ghi đè, tên dataset đang chọn)."""
    overrides, dataset = {}, ""
    file = path(project)
    if not file.is_file():
        return overrides, dataset
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key == DATA_KEY:
            dataset = value
        else:
            overrides[key] = value
    return overrides, dataset


def save(project, overrides, dataset=""):
    file = path(project)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# State của tools/stack. Không commit; xoá file này để quay về mặc định."]
        if dataset:
            lines.append("%s=%s" % (DATA_KEY, dataset))
        lines += ["%s=%s" % (k, v) for k, v in sorted(overrides.items())]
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
