"""Vòng đời stack: đọc container, build, start, stop, down."""

import time

from . import schema as S
from .docker import project_containers, sh
from .ui import TTY, ToolError, doing, ok, since, warn

WAIT = 300  # giây chờ một service chạy và healthy


def containers(stack):
    return project_containers(stack.project)


def by_service(stack, found=None):
    groups = {}
    for c in containers(stack) if found is None else found:
        groups.setdefault(c["service"], []).append(c)
    return groups


def expand(stack, names):
    """Tên nhóm → service; giữ thứ tự, bỏ trùng."""
    out = []
    for name in names or []:
        if name in stack.groups:
            members = stack.groups[name]
        elif name in stack.services:
            members = [name]
        else:
            raise ToolError(
                "Không biết service hay nhóm `%s`. Nhóm: %s. Service: %s"
                % (name, ", ".join(stack.groups) or "không có", ", ".join(stack.services) or "không có"),
                2,
            )
        out += [m for m in members if m not in out]
    return out


def image_name(stack, service):
    spec = stack.services[service]
    return spec["image"] or "%s-%s" % (stack.project, service)


def missing_images(stack, only=None):
    """Service có `build` mà máy chưa có image. `only`: chỉ xét các service này (mặc định: cả stack)."""
    wanted = []
    scope = stack.active() if only is None else list(only)
    for service in scope + [s["run"] for _, s in S.all_steps(stack) if s["kind"] == "run"]:
        if service in stack.services and stack.services[service]["build"] and service not in wanted:
            wanted.append(service)
    if not wanted:
        return []
    names = [image_name(stack, s) for s in wanted]
    rc, _, err = sh(["docker", "image", "inspect"] + names)
    missing = [s for s in wanted if "No such image: %s" % image_name(stack, s) in err]
    if rc and not missing:
        raise ToolError("Không kiểm được image của stack: %s" % " ".join(err.split()[:12]))
    return missing


def ensure_built(stack, only=None):
    missing = missing_images(stack, only)
    if missing:
        raise ToolError(
            "Stack `%s` chưa được build trên máy này (thiếu image của %s). Chạy: tools/stack %s build"
            % (stack.name, ", ".join(missing), stack.name)
        )


def state_of(stack, service, found=None):
    """(trạng thái, health) của một service; ("", "") khi chưa có container."""
    mine = by_service(stack, found).get(service) or []
    running = [c for c in mine if c["state"] == "running"]
    if running:
        return "running", running[0]["health"]
    return (mine[0]["state"], "") if mine else ("", "")


def label(state, health):
    if state == "running":
        return health or "running"
    return state or "chưa bật"


def lagging(stack, service, grouped=None):
    """Vì sao một service chưa đạt; rỗng khi đang chạy và healthy. `grouped`: kết quả của `by_service`."""
    mine = (grouped if grouped is not None else by_service(stack)).get(service) or []
    running = [c for c in mine if c["state"] == "running"]
    if not mine:
        return "chưa bật"
    if not running:
        return mine[0]["state"]
    if stack.services[service]["healthcheck"] and not any(c["health"] == "healthy" for c in running):
        return running[0]["health"] or "starting"
    return ""


def pending(stack, services, found=None):
    """Các service chưa chạy và healthy, kèm lý do: `db (exited)`."""
    found = by_service(stack, found)
    out = []
    for service in services:
        lag = lagging(stack, service, found)
        if lag:
            out.append("%s (%s)" % (service, lag))
    return out


def wait_healthy(stack, services, timeout=WAIT):
    """Chờ các service chạy và healthy. Trả danh sách chưa đạt (rỗng là đạt)."""
    t0 = time.time()
    while True:
        waiting = pending(stack, services)
        broken = [w for w in waiting if any(w.endswith("(%s)" % s) for s in ("unhealthy", "exited", "dead"))]
        if not waiting or broken or time.time() - t0 > timeout:
            return waiting
        time.sleep(1)


def require_running(stack, service, timeout=60):
    """Để exec vào một service: container phải đang chạy, và healthy nếu có healthcheck."""
    if wait_healthy(stack, [service], timeout):
        raise ToolError(
            "service `%s` chưa chạy và healthy (%s). Chạy `tools/stack %s start %s` hoặc thêm bước `start` trước."
            % (service, lagging(stack, service), stack.name, service)
        )


def build(stack, services=(), pull=False, no_cache=False, stream=None):
    services = expand(stack, services)
    args = ["build"] + (["--pull"] if pull else []) + (["--no-cache"] if no_cache else []) + list(services)
    doing("Build image" + (" cho %s" % ", ".join(services) if services else ""))
    t0 = time.time()
    show = TTY if stream is None else stream
    stack.compose.call(args, capture=not (show or stack.verbose))
    if not containers(stack):
        stack.compose.call(["create"])
    ok("build", since(t0))


def start(stack, names=(), wait=True, timeout=None, quiet=False):
    """`compose up -d` không build: tạo lại container có cấu hình đã đổi. Trả service chưa đạt.
    `quiet=True`: không in gì khi mọi service đã chạy và healthy từ trước."""
    services = expand(stack, names)
    ensure_built(stack)
    limit = timeout or WAIT
    args = ["up", "-d", "--no-build"] + (["--wait", "--wait-timeout", str(limit)] if wait else []) + services
    targets = services or stack.active()
    was_pending = pending(stack, targets)
    if was_pending or not quiet:
        doing("Bật " + (", ".join(targets) if targets else "cả stack"))
    t0 = time.time()
    try:
        stack.compose.call(args, timeout=limit + 60, capture=not TTY)
    except ToolError as e:
        waiting = pending(stack, targets)
        raise ToolError(e.message + ("\nService chưa đạt: " + ", ".join(waiting) if waiting else ""), 1)
    found = containers(stack)
    waiting = pending(stack, targets, found) if wait else []
    if was_pending or waiting or not quiet:
        ok("start", "%s · %s" % (", ".join("%s %s" % (s, label(*state_of(stack, s, found))) for s in targets), since(t0)))
    return waiting


def recreate(stack):
    """Tạo lại container có cấu hình đã đổi mà không bật gì: app tắt vẫn nhận config mới cho lần bật sau."""
    stack.compose.call(["create"], capture=not TTY, timeout=WAIT)


def ensure_infra(stack, run=False):
    """Trước khi đọc cấu hình stack: mọi service đã có container, hạ tầng đang chạy khi `run`."""
    ensure_built(stack, stack.before_gate())
    if not containers(stack):
        recreate(stack)
    early = stack.before_gate()
    if run and early and pending(stack, early):
        start(stack, early)


def stop(stack, names=()):
    """Dừng service; không truyền tên thì dừng cả stack. Trả danh sách đã dừng."""
    services = expand(stack, names)
    found = by_service(stack)
    # Không truyền tên thì tắt cả stack, app trước hạ tầng; truyền tên thì giữ đúng danh sách đó.
    order = services or sorted(found, key=lambda s: list(stack.services).index(s) if s in stack.services else 0, reverse=True)
    targets = [s for s in order if any(c["state"] == "running" for c in found.get(s) or [])]
    if not targets:
        return []
    doing("Tắt " + ", ".join(targets))
    stack.compose.call(["stop"] + targets, timeout=WAIT, capture=not TTY)
    return targets


def down(stack, volumes=False):
    """Tắt và gỡ container. `volumes=True`: gỡ luôn các volume dữ liệu test đã khai báo."""
    if volumes and stack.shared:
        raise ToolError("Stack dùng chung instance với dữ liệu dev: không gỡ volume được.", 2)
    if not containers(stack):
        return []
    doing("Tắt và gỡ container")
    stack.compose.call(["down"], timeout=WAIT, capture=not TTY)
    removed = []
    for name in stack.data["volumes"] if volumes else []:
        full = stack.volumes.get(name, name)
        rc, _, err = sh(["docker", "volume", "rm", full])
        if rc:
            warn("Không gỡ được volume %s: %s" % (full, " ".join(err.split()[-4:])))
        else:
            removed.append(full)
    return removed
