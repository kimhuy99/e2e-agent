"""Kiểm tra hình dạng của manifest: bước (step), phép kiểm tra (check), dữ liệu, nhóm, app…

Mọi hàm nhận một `Problems` để gom đủ lỗi rồi báo một lần; trả về dữ liệu đã chuẩn hoá.
"""

import difflib
from collections import OrderedDict

from .ui import ToolError

COMMANDS = ("status", "info", "doctor", "build", "up", "start", "stop", "reset", "switch", "gate", "warm", "logs", "exec", "run", "env", "down", "report")
BUILTIN_COMMANDS = ("list",) + COMMANDS  # `commands` của manifest không được trùng tên lệnh có sẵn
LIFECYCLE = ("infra", "app", "worker")  # nhóm có nghĩa riêng: hạ tầng, app, worker
HOOKS = ("up", "build", "reset")
TOP_KEYS = ("name", "description", "dir", "compose", "data", "groups", "apps", "gate", "variants", "commands", "hooks", "observe", "db", "accounts")
STEP_KINDS = ("volume", "exec", "run", "http", "host", "start", "stop")
STEP_KEYS = {
    "volume": ("volume",),
    "exec": ("exec", "shell", "command", "env", "user"),
    "run": ("run", "shell", "command", "env", "user", "no_deps"),
    "http": ("http", "method", "expect", "json", "headers", "body"),
    "host": ("host",),
    "start": ("start",),
    "stop": ("stop",),
}
STEP_COMMON = ("name", "timeout", "allow_fail")
FORMS = ("var", "sql", "http", "host", "shell", "command", "note")
COMPAT = ("equals", "not_equals", "contains", "not_contains", "matches", "not_matches", "empty", "local")
CHECK_KEYS = ("name", "service", "blocking", "hint", "mask", "timeout", "method", "expect", "json", "headers") + FORMS + COMPAT
KIND = {"var": "env", "sql": "sql", "http": "http", "host": "host", "note": "note"}


class Problems:
    """Gom lỗi của manifest để báo một lần."""

    def __init__(self):
        self.items = []

    def add(self, where, message):
        self.items.append("%s: %s" % (where, message))

    def raise_if_any(self, manifest):
        if self.items:
            raise ToolError(
                "Manifest %s có %d lỗi:\n  - %s" % (manifest, len(self.items), "\n  - ".join(self.items)), 2
            )


def unknown(obj, allowed, where, p):
    """Báo khoá lạ, gợi ý khoá gần đúng khi viết sai chính tả."""
    for key in obj:
        if key not in allowed:
            near = difflib.get_close_matches(str(key), list(allowed), n=1)
            p.add(where, "không dùng được khoá `%s`%s" % (key, " — ý bạn là `%s`?" % near[0] if near else ""))


def mapping(value, where, p):
    """Mapping tuỳ chọn: thiếu hay rỗng coi như `{}`."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        p.add(where, "phải là một mapping, thấy %s" % kind_of(value))
        return {}
    return value


def kind_of(value):
    if value is None:
        return "rỗng"
    return type(value).__name__


def names(value, where, p):
    """Danh sách tên: nhận chuỗi hoặc list chuỗi."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return list(value)
    p.add(where, "phải là chuỗi hoặc list chuỗi, thấy %s" % kind_of(value))
    return []


def number(value, where, p):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        p.add(where, "phải là số dương (giây), thấy %r" % (value,))
        return None
    return value


def command_args(obj, where, p, pair=True):
    """`env`, `user`, và cặp `shell`/`command`. `pair=True`: cần đúng một trong hai."""
    if pair and ("shell" in obj) == ("command" in obj):
        p.add(where, "cần đúng một trong `shell` (chuỗi) hoặc `command` (list)")
    if "shell" in obj and not isinstance(obj["shell"], str):
        p.add(where + ".shell", "phải là chuỗi")
    if "command" in obj:
        cmd = obj["command"]
        valid = all(isinstance(x, (str, int)) and not isinstance(x, bool) for x in cmd) if isinstance(cmd, list) else False
        if not cmd or not valid:
            p.add(where + ".command", "phải là list không rỗng các tham số")
    if "env" in obj:
        for key, value in mapping(obj["env"], where + ".env", p).items():
            if not isinstance(key, str) or isinstance(value, (dict, list)) or value is None:
                p.add(where + ".env", "`%s` phải là chuỗi hoặc số" % key)
    if "user" in obj and not isinstance(obj["user"], str):
        p.add(where + ".user", "phải là chuỗi")


def step(value, where, p):
    """Một bước của reset, lệnh tuỳ chỉnh hay hook."""
    if not isinstance(value, dict):
        p.add(where, "phải là một mapping")
        return None
    found = [k for k in STEP_KINDS if k in value]
    if len(found) != 1:
        p.add(where, "cần đúng một khoá trong %s (thấy: %s)" % (", ".join(STEP_KINDS), ", ".join(map(str, value)) or "không có"))
        return None
    kind = found[0]
    unknown(value, STEP_COMMON + STEP_KEYS[kind], where, p)
    out = dict(value)
    out["kind"] = kind
    if kind in ("exec", "run"):
        command_args(value, where, p)
        if not isinstance(value.get(kind), str):
            p.add(where + "." + kind, "phải là tên service")
    elif kind == "http":
        if not isinstance(value["http"], str):
            p.add(where + ".http", "phải là URL")
    elif kind in ("volume", "host"):
        if not isinstance(value[kind], (str, list)):
            p.add(where + "." + kind, "phải là chuỗi hoặc list")
        else:
            out[kind] = names(value[kind], where + "." + kind, p) if kind == "volume" else value[kind]
    else:
        out[kind] = names(value[kind], where + "." + kind, p)
    if "timeout" in value:
        number(value["timeout"], where + ".timeout", p)
    if "allow_fail" in value and not isinstance(value["allow_fail"], bool):
        p.add(where + ".allow_fail", "phải là true hoặc false")
    return out


def steps(value, where, p, required=False):
    if value is None:
        if required:
            p.add(where, "bắt buộc: list các bước")
        return []
    if not isinstance(value, list):
        p.add(where, "phải là list các bước")
        return []
    out = []
    for i, entry in enumerate(value):
        done = step(entry, "%s[%d]" % (where, i), p)
        if done:
            out.append(done)
    return out


def form(obj, where, p):
    """Dạng của một phép kiểm tra: đúng một trong var, sql, http, host, shell, command."""
    found = [f for f in FORMS if f in obj]
    if len(found) != 1:
        p.add(where, "cần đúng một dạng trong %s (thấy: %s)" % (", ".join(FORMS), ", ".join(map(str, obj)) or "không có"))
        return None
    name = found[0]
    if name in ("var", "sql", "http", "host", "note") and not isinstance(obj[name], str):
        p.add(where + "." + name, "phải là chuỗi")
    if name in ("shell", "command"):
        command_args({name: obj[name]}, where, p, pair=False)
    return name


def probe(value, where, p):
    """Cách đọc một giá trị từ stack: dùng cho `data.current` và điểm quan sát."""
    obj = mapping(value, where, p)
    if not obj:
        return None
    unknown(obj, ("service", "var", "sql", "shell", "command"), where, p)
    name = form(obj, where, p)
    if name is None:
        return None
    if name in ("var", "shell", "command") and not isinstance(obj.get("service"), str):
        p.add(where + ".service", "cần tên service")
    out = dict(obj)
    out["kind"] = KIND.get(name, "exec")
    return out


def check(value, where, p):
    """Một phép kiểm tra: một dạng + đúng một phép so sánh (trừ `http`, `host`, lệnh trong container)."""
    obj = mapping(value, where, p)
    if not obj:
        return None
    unknown(obj, CHECK_KEYS, where, p)
    name = form(obj, where, p)
    if name is None:
        return None
    out = dict(obj)
    out["kind"] = KIND.get(name, "exec")
    compared = [c for c in COMPAT if c in obj]
    if name == "note" and compared:
        p.add(where + ".note", "chỉ là dòng thông báo: không kèm phép so sánh")
    if len(compared) > 1 or (name in ("var", "sql") and len(compared) != 1):
        p.add(where, "cần đúng một phép so sánh trong %s (thấy: %s)" % (", ".join(COMPAT), ", ".join(compared) or "không có"))
    if name in ("var", "shell", "command") and not isinstance(obj.get("service"), str):
        p.add(where + ".service", "cần tên service")
    if name == "var":
        out["name"] = obj.get("name") or obj["var"]
    if not isinstance(out.get("name"), str) or not out.get("name"):
        p.add(where + ".name", "cần `name`: nhãn in ra của dòng kiểm tra")
    for key in ("blocking", "mask"):
        if key in obj and not isinstance(obj[key], bool):
            p.add(where + "." + key, "phải là true hoặc false")
    if "empty" in obj and not isinstance(obj["empty"], bool):
        p.add(where + ".empty", "phải là true hoặc false")
    if "timeout" in obj:
        number(obj["timeout"], where + ".timeout", p)
    return out


def checks(value, where, p):
    if value is None:
        return []
    if not isinstance(value, list):
        p.add(where, "phải là list các phép kiểm tra")
        return []
    out = []
    for i, entry in enumerate(value):
        done = check(entry, "%s[%d]" % (where, i), p)
        if done:
            out.append(done)
    return out


def data(value, where, p):
    """`data`: cách tạo lại dữ liệu test; stack dùng-xong-bỏ hay instance dùng chung."""
    out = {"mode": "disposable", "source": "seed", "volumes": [], "reset": [], "verify": [], "current": None, "datasets": OrderedDict()}
    obj = mapping(value, where, p)
    if value is None:
        p.add(where, "bắt buộc: cách tạo lại dữ liệu test của stack")
    unknown(obj, ("mode", "source", "volumes", "reset", "verify", "current", "datasets"), where, p)
    mode = obj.get("mode", "disposable")
    if mode not in ("disposable", "shared"):
        p.add(where + ".mode", "chỉ nhận `disposable` hoặc `shared`, thấy %r" % (mode,))
    out["mode"] = mode
    if not isinstance(obj.get("source", "seed"), str):
        p.add(where + ".source", "phải là chuỗi: tên nguồn dữ liệu để ghi vào báo cáo")
    out["source"] = obj.get("source", "seed")
    out["volumes"] = names(obj.get("volumes", []), where + ".volumes", p)
    out["reset"] = steps(obj.get("reset"), where + ".reset", p, required=True)
    out["verify"] = checks(obj.get("verify"), where + ".verify", p)
    if mode != "shared":
        shared_only = [k for k in ("current", "datasets") if k in obj]
        if shared_only:
            p.add(where, "`%s` chỉ dùng khi `mode: shared`" % "`, `".join(shared_only))
        return out
    if out["volumes"]:
        p.add(where + ".volumes", "không khai báo khi `mode: shared`: volume chứa cả dữ liệu dev")
    for i, entry in enumerate(out["reset"]):
        if entry["kind"] == "volume":
            p.add("%s.reset[%d]" % (where, i), "không dùng được `volume` khi `mode: shared`: xoá volume là xoá cả dữ liệu dev")
    out["current"] = probe(obj.get("current"), where + ".current", p)
    if out["current"] is None:
        p.add(where + ".current", "bắt buộc khi `mode: shared`: cách đọc dataset mà stack đang chạy")
    sets = mapping(obj.get("datasets"), where + ".datasets", p)
    if not sets:
        p.add(where + ".datasets", "bắt buộc khi `mode: shared`: ít nhất một dataset có `test: true`")
    for name, spec in sets.items():
        at = "%s.datasets.%s" % (where, name)
        spec = mapping(spec, at, p)
        unknown(spec, ("description", "test", "env", "equals", "matches"), at, p)
        if not isinstance(spec.get("test", False), bool):
            p.add(at + ".test", "phải là true hoặc false")
        if not ("equals" in spec) ^ ("matches" in spec):
            p.add(at, "cần đúng một trong `equals` (so khớp đúng) hoặc `matches` (regex)")
        env = mapping(spec.get("env"), at + ".env", p)
        if any(isinstance(v, (list, dict)) or v is None for v in env.values()):
            p.add(at + ".env", "giá trị phải là chuỗi hoặc số")
        out["datasets"][str(name)] = {
            "description": str(spec.get("description", "")),
            "test": spec.get("test", False) is True,
            "env": {str(k): str(v) for k, v in env.items()},
            "equals": spec.get("equals"),
            "matches": spec.get("matches"),
        }
    if sets and not any(d["test"] for d in out["datasets"].values()):
        p.add(where + ".datasets", "cần ít nhất một dataset có `test: true`")
    return out


def all_steps(stack):
    """Mọi bước khai báo trong manifest, kèm vị trí để báo lỗi."""
    out = [("data.reset[%d]" % i, s) for i, s in enumerate(stack.data["reset"])]
    for name, command in stack.commands.items():
        out += [("commands.%s.steps[%d]" % (name, i), s) for i, s in enumerate(command["steps"])]
    for name, hook in stack.hooks.items():
        for phase in ("before", "after"):
            out += [("hooks.%s.%s[%d]" % (name, phase, i), s) for i, s in enumerate(hook[phase])]
    return out


def every_check(stack):
    return list(stack.data["verify"]) + list(stack.checks)


def all_probes(stack):
    out = []
    if stack.data["current"]:
        out.append(("data.current", stack.data["current"]))
    out += [("observe[%d]" % i, o) for i, o in enumerate(stack.observe) if "url" not in o]
    return out
