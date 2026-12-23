"""Chạy một danh sách bước: dùng cho reset, lệnh tuỳ chỉnh và hook.

Bước: volume (xoá volume dữ liệu test), exec (trong container đang chạy), run (container một lần),
http, host (trên máy host), start, stop.
"""

import os
import subprocess
import time

from . import lifecycle, netutil
from .docker import sh, tail
from .ui import ToolError, bad, doing, ok, first_line, since

DEFAULT_TIMEOUT = 300


def exec_in(stack, service, argv, env=None, user=None, timeout=None):
    """Chạy lệnh trong container đang chạy. Trả (rc, stdout, stderr)."""
    args = ["exec", "-T"]
    for key, value in (env or {}).items():
        args += ["-e", "%s=%s" % (key, value)]
    if user:
        args += ["--user", str(user)]
    return stack.compose.call(args + [service] + [str(a) for a in argv], timeout=timeout, check=False)


def argv_of(step):
    if "command" in step:
        return [str(a) for a in step["command"]]
    return ["sh", "-c", step["shell"]]


def host_run(argv, cwd, env, timeout=None):
    """Chạy lệnh trên máy host. Trả (rc, stdout, stderr)."""
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except FileNotFoundError:
        return 127, "", "Không thấy lệnh `%s`" % argv[0]
    except subprocess.TimeoutExpired:
        return 124, "", "Lệnh trên host quá thời gian %ss" % timeout
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def host_env(stack):
    env = dict(os.environ)
    env.update(stack.dataset_env)
    env.update(E2E_STACK=stack.name, E2E_PROJECT=stack.project, E2E_STACK_DIR=str(stack.dir))
    return env


def _volume(stack, step):
    wanted = []
    for name in step["volume"]:
        wanted += list(stack.data["volumes"]) if name == "*" else [name]
    if not wanted:
        raise ToolError("không có volume nào để xoá: khai báo `data.volumes` trong manifest")
    if lifecycle.containers(stack):
        stack.compose.call(["down"], timeout=lifecycle.WAIT)
    full = [stack.volumes.get(name, name) for name in wanted]
    for name in full:
        rc, _, err = sh(["docker", "volume", "rm", name])
        if rc:
            raise ToolError("không xoá được volume %s: %s" % (name, tail(err, 3)))
    if stack.before_gate():
        lifecycle.start(stack, stack.before_gate())
    return "đã xoá %s" % ", ".join(full)


def _exec(stack, step):
    service = step["exec"]
    lifecycle.require_running(stack, service)
    rc, out, err = exec_in(stack, service, argv_of(step), step.get("env"), step.get("user"), step.get("timeout") or DEFAULT_TIMEOUT)
    if rc:
        raise ToolError("exit %s%s" % (rc, "\n" + tail(err or out, 15) if (err or out).strip() else ""))
    return first_line(out)


def _run(stack, step):
    args = ["run", "--rm", "-T"] + (["--no-deps"] if step.get("no_deps") else [])
    for key, value in (step.get("env") or {}).items():
        args += ["-e", "%s=%s" % (key, value)]
    rc, out, err = stack.compose.call(
        args + [step["run"]] + argv_of(step), timeout=step.get("timeout") or DEFAULT_TIMEOUT, check=False
    )
    if rc:
        raise ToolError("exit %s%s" % (rc, "\n" + tail(err or out, 15) if (err or out).strip() else ""))
    return first_line(out)


def _http(stack, step):
    url = netutil.resolve(stack, step["http"])
    headers = dict(step.get("headers") or {})
    body = step.get("body")
    if body is not None and not isinstance(body, (str, bytes)):
        body = str(body)
    status, payload = netutil.request(url, step.get("method", "GET"), headers, body, step.get("timeout") or 10)
    expect = step.get("expect", "200-399")
    if not netutil.status_matches(expect, status):
        raise ToolError("HTTP %s, mong %s: %s" % (status, expect, first_line(payload.decode("utf-8", "replace"))))
    return "HTTP %s" % status


def _host(stack, step):
    spec = step["host"]
    argv = ["/bin/sh", "-c", spec] if isinstance(spec, str) else [str(x) for x in spec]
    rc, out, err = host_run(argv, str(stack.dir), host_env(stack), step.get("timeout") or DEFAULT_TIMEOUT)
    if rc:
        raise ToolError("exit %s%s" % (rc, "\n" + tail(err or out, 15) if (err or out).strip() else ""))
    return first_line(out)


def _start(stack, step):
    waiting = lifecycle.start(stack, step["start"])
    if waiting:
        raise ToolError("chưa chạy và healthy: %s" % ", ".join(waiting))
    return "đang chạy"


def _stop(stack, step):
    stopped = lifecycle.stop(stack, step["stop"])
    return "đã tắt %s" % ", ".join(stopped) if stopped else "không gì đang chạy"


HANDLERS = {
    "volume": _volume,
    "exec": _exec,
    "run": _run,
    "http": _http,
    "host": _host,
    "start": _start,
    "stop": _stop,
}


def describe(step):
    target = step[step["kind"]]
    if isinstance(target, list):
        target = " ".join(str(x) for x in target)
    text = str(target)
    return "%s %s" % (step["kind"], text if len(text) <= 90 else text[:89] + "…")


def run(stack, steps, title=None):
    """Chạy tuần tự. Bước lỗi thì dừng, trừ khi bước đó có `allow_fail`.

    Bước `start`, `stop` tự in kết quả nên không in thêm dòng riêng.
    """
    if title and any(not step.get("name") for step in steps):
        doing(title)
    for index, step in enumerate(steps, 1):
        quiet = step["kind"] in ("start", "stop")
        label = step.get("name") or describe(step)
        t0 = time.time()
        if not quiet:
            doing(label)
        try:
            detail = HANDLERS[step["kind"]](stack, step)
        except ToolError as e:
            if step.get("allow_fail"):
                bad("bước %d" % index, "%s — bỏ qua vì allow_fail" % first_line(e.message))
                continue
            raise ToolError("Bước %d (%s) thất bại: %s" % (index, label, e.message), 1)
        if not quiet:
            ok("bước %d" % index, since(t0) + (" · " + detail if detail else ""))
