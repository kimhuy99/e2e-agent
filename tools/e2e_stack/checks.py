"""Cổng: mỗi phép kiểm tra in một dòng; một dòng FAIL đang chặn là vòng bị chặn.

Dòng có sẵn: `data` (stack đang ở dữ liệu test), `services` (hạ tầng chạy và healthy), `env` (biến trong
state đã tới container). Các dòng còn lại khai báo trong manifest: var (env của container), sql, http,
host, shell/command trong container.
"""

import json
import re

from . import lifecycle, netutil
from .steps import exec_in, host_env, host_run
from .ui import ToolError, bad, first_line, mask, note, ok

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal")
URL = re.compile(r"[a-z][a-z0-9+.-]*://(?:[^\s/@]+@)?(\[[^\]]+\]|[^/\s:@]+)", re.I)
HOST = re.compile(r"^\s*([a-z0-9_.-]+)(?::\d+)?\s*$", re.I)
COMPAT = ("equals", "not_equals", "contains", "not_contains", "matches", "not_matches", "empty", "local")


def line(name, kind, passed, detail, hint="", blocking=True):
    return {"name": name, "kind": kind, "ok": passed, "detail": detail, "hint": hint, "blocking": blocking}


def show(lines):
    for entry in lines:
        if entry is None:
            continue
        detail = entry["detail"]
        if not entry["ok"] and entry["hint"]:
            detail += "  → " + entry["hint"]
        if entry["ok"]:
            ok(entry["name"], detail)
        elif entry["blocking"]:
            bad(entry["name"], detail)
        else:
            note(entry["name"], detail)


def blocked(lines):
    return [entry for entry in lines if entry and entry["blocking"] and not entry["ok"]]


def is_local(value, stack):
    """Rỗng, hoặc mọi host trong giá trị là máy này hay một service của stack."""
    value = (value or "").strip()
    if not value:
        return True
    hosts = [h.lower() for h in URL.findall(value)]
    bare = HOST.match(value)
    if not hosts and bare:
        hosts = [bare.group(1).lower()]
    return bool(hosts) and all(h in LOCAL_HOSTS or h in stack.services for h in hosts)


def container_env(stack, service, var):
    mine = [c for c in lifecycle.containers(stack) if c["service"] == service]
    running = [c for c in mine if c["state"] == "running"] or mine
    if not running:
        raise ToolError("service `%s` chưa có container" % service)
    return running[0]["env"].get(var)


def probe_argv(stack, probe):
    """Tham số chạy trong container cho probe dạng sql, shell hoặc command."""
    if "sql" in probe:
        client = stack.db
        if "command" in client:
            return [str(a) for a in client["command"]] + [probe["sql"]]
        return ["sh", "-c", client["shell"] + ' "$@"', "sh", probe["sql"]]
    if "command" in probe:
        return [str(a) for a in probe["command"]]
    return ["sh", "-c", probe["shell"]]


def read(stack, probe):
    """Giá trị thực tế mà một phép kiểm tra đọc được. `probe["kind"]`: env, sql, exec, http, host."""
    kind = probe["kind"]
    if kind == "note":
        return probe["note"]
    if kind == "env":
        return container_env(stack, probe["service"], probe["var"])
    if kind == "http":
        url = netutil.resolve(stack, probe["http"])
        return netutil.request(url, probe.get("method", "GET"), dict(probe.get("headers") or {}), probe.get("body"), probe.get("timeout") or 5)
    if kind == "host":
        argv = ["/bin/sh", "-c", probe["host"]] if isinstance(probe["host"], str) else [str(x) for x in probe["host"]]
        return host_run(argv, str(stack.dir), host_env(stack), probe.get("timeout") or 60)
    service = stack.db["service"] if kind == "sql" else probe["service"]
    lifecycle.require_running(stack, service)
    rc, out, err = exec_in(stack, service, probe_argv(stack, probe), timeout=probe.get("timeout") or 60)
    if rc:
        raise ToolError("lệnh thất bại (exit %s): %s" % (rc, first_line(err or out)))
    return out.strip()


def same(actual, want):
    if actual == str(want).strip():
        return True
    try:
        return float(actual) == float(want)
    except ValueError:
        return False


def judge(value, check, stack):
    """So giá trị thực tế với phép so sánh. Trả (đạt, mô tả, giá trị để in)."""
    kind = check["kind"]
    compared = [k for k in COMPAT if k in check]
    if kind == "note":
        return True, str(value), None
    if kind == "http":
        status, body = value
        actual = body.decode("utf-8", "replace").strip()
        head = "HTTP %s" % status
        if not netutil.status_matches(check.get("expect", "200-399"), status):
            return False, "%s, mong %s" % (head, check["expect"]), head
        if check.get("json"):
            try:
                data = json.loads(actual)
            except ValueError:
                return False, head + " nhưng body không phải JSON", head
            for path, want in check["json"].items():
                got = netutil.json_get(data, path)
                if str(got) != str(want):
                    return False, "%s, `%s` thực tế %r, mong %r" % (head, path, got, want), head
        if not compared:
            return True, head, head
    elif kind == "host" and not compared:
        rc, _, err = value
        return rc == 0, "exit %s%s" % (rc, "" if rc == 0 else " · " + first_line(err)), "exit %s" % rc
    elif kind == "host":
        actual = value[1].strip()
    elif kind == "exec" and not compared:
        return True, "exit 0", "exit 0"
    else:
        actual = "" if value is None else str(value).strip()
    shown = first_line(mask(actual, check.get("var", ""), check.get("mask", False)) or "<trống>", 90)
    for key in compared:
        want = check[key]
        passed = {
            "equals": lambda: same(actual, want),
            "not_equals": lambda: not same(actual, want),
            "contains": lambda: str(want) in actual,
            "not_contains": lambda: str(want) not in actual,
            "matches": lambda: re.search(str(want), actual) is not None,
            "not_matches": lambda: re.search(str(want), actual) is None,
            "empty": lambda: (actual == "") == bool(want),
            "local": lambda: is_local(actual, stack),
        }[key]()
        want_text = {"local": "host local", "empty": "rỗng" if want else "khác rỗng"}.get(key, want)
        if not passed:
            return False, ("thực tế %s, mong không %s" if key.startswith("not_") else "thực tế %s, mong %s") % (shown, want_text), shown
        good = {
            "equals": "= %s" % shown,
            "not_equals": "khác %s" % want,
            "contains": "chứa %r" % want,
            "not_contains": "không chứa %r" % want,
            "matches": "khớp /%s/" % want,
            "not_matches": "không khớp /%s/" % want,
            "empty": "<trống>" if want else "khác rỗng",
            "local": "host local (%s)" % shown,
        }[key]
        return True, good, shown
    return True, shown, shown


def run(stack, check):
    """Chạy một phép kiểm tra của manifest. Trả một dòng."""
    base = {
        "name": check["name"],
        "kind": check["kind"],
        "blocking": check.get("blocking", check["kind"] != "note"),
        "hint": check.get("hint", ""),
    }
    try:
        passed, detail, value = judge(read(stack, check), check, stack)
    except ToolError as e:
        return dict(base, ok=False, detail="không đọc được: " + first_line(e.message), value=None)
    return dict(base, ok=passed, detail=detail, value=value)


def read_current(stack):
    """Shared mode: (giá trị đọc được, tên dataset khớp hoặc "")."""
    probe = stack.data["current"]
    value = read(stack, probe)
    value = "" if value is None else str(value).strip()
    for name, spec in stack.data["datasets"].items():
        if spec["equals"] is not None:
            if same(value, spec["equals"]):
                return value, name
        elif spec["matches"] and re.search(str(spec["matches"]), value):
            return value, name
    return value, ""


def data_line(stack):
    data = stack.data
    if data["mode"] != "shared":
        return line("data", "data", True, "disposable · nguồn %s · mỗi vòng tạo lại bằng `reset`" % data["source"])
    try:
        value, matched = read_current(stack)
    except ToolError as e:
        return line("data", "data", False, "không đọc được dataset đang chạy: " + first_line(e.message))
    shown = mask(value, data["current"].get("var", "")) or "<trống>"
    if matched and data["datasets"][matched]["test"]:
        return line("data", "data", True, "dataset `%s` (dữ liệu test) · thực tế %s" % (matched, shown))
    where = "dataset `%s` (dữ liệu dev)" % matched if matched else "không nhận ra dataset"
    return line(
        "data",
        "data",
        False,
        "%s · thực tế %s" % (where, shown),
        "chạy `tools/stack %s switch %s --yes`" % (stack.name, stack.test_dataset()),
    )


def services_line(stack):
    if stack.gate_services is not None:
        required = lifecycle.expand(stack, stack.gate_services)
    else:
        required = stack.group("infra") or stack.before_gate()
    waiting = lifecycle.pending(stack, required)
    if waiting:
        hint_group = " ".join(stack.gate_services) if stack.gate_services else "infra"
        return line(
            "services",
            "services",
            False,
            "chưa đạt: %s" % ", ".join(waiting),
            "chạy `tools/stack %s start %s` rồi kiểm lại" % (stack.name, hint_group),
        )
    return line(
        "services",
        "services",
        True,
        "%d/%d service đang chạy và healthy: %s" % (len(required), len(required), ", ".join(required)),
    )


def state_line(stack):
    """Biến ghi trong state đã tới container đang chạy chưa."""
    if not stack.overrides:
        return None
    stale = []
    for c in lifecycle.containers(stack):
        if c["state"] != "running":
            continue
        for key, want in stack.overrides.items():
            if key in c["env"] and c["env"][key] != want:
                stale.append("%s: %s=%s" % (c["service"], key, mask(c["env"][key], key)))
    shown = ", ".join("%s=%s" % (k, mask(v, k)) for k, v in sorted(stack.overrides.items()))
    if stale:
        return line(
            "env",
            "env",
            False,
            "container chưa nhận biến của state (%s): %s" % (shown, "; ".join(stale)),
            "chạy `tools/stack %s up` hoặc `start` để tạo lại container" % stack.name,
        )
    return line("env", "env", True, "state: %s" % shown)
