"""Các lệnh của một vòng: up, reset, gate, switch, warm, status, info."""

import calendar
import json
import os
import re
import sys
import time
from datetime import datetime
from urllib.parse import urljoin

from . import checks, lifecycle, netutil, state
from .docker import image_created, sh
from .steps import run as run_steps
from .ui import TTY, ToolError, bad, confirm, emit, first_line, heading, item, mask, ok, since, warn

WARM = 150  # giây chờ một app trả lời sau khi bật


def late(stack):
    """Service chỉ bật sau cổng: nhóm app và worker."""
    return stack.group("app") + stack.group("worker")


def run_hook(stack, command, phase):
    hooks = stack.hooks.get(command) or {}
    if hooks.get(phase):
        run_steps(stack, hooks[phase], "Hook %s.%s" % (command, phase))


def ago(stamp):
    """Thời điểm (giây epoch) → `5 phút trước`; trong hôm nay thì in giờ."""
    if not stamp:
        return "?"
    delta = time.time() - stamp
    if delta < 0:
        return "vừa xong"
    if delta < 90:
        return "%d giây trước" % delta
    if delta < 3600:
        return "%d phút trước" % (delta // 60)
    if delta < 86400:
        return "%d giờ trước" % (delta // 3600)
    return datetime.fromtimestamp(stamp).strftime("%d/%m %H:%M")


def epoch(text):
    """Thời điểm của Docker (`2026-12-22T10:15:04.123456789Z`) → giây epoch; 0 nếu không đọc được."""
    found = re.match(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})", text or "")
    return calendar.timegm(time.strptime(found.group(1), "%Y-%m-%dT%H:%M:%S")) if found else 0


def readable_dataset(stack):
    """Đủ điều kiện đọc dataset đang chạy: container đã có, hạ tầng đang chạy nếu cách đọc cần."""
    lifecycle.ensure_infra(stack, run=stack.data["current"]["kind"] in ("sql", "exec"))


def git_code(stack):
    """Nhánh, commit, số file đổi của thư mục stack; None khi không nằm trong repo git."""
    try:
        rc, branch, _ = sh(["git", "-C", str(stack.dir), "rev-parse", "--abbrev-ref", "HEAD"])
        if rc:
            return None
        rc, commit, _ = sh(["git", "-C", str(stack.dir), "rev-parse", "--short", "HEAD"])
        rc, status, _ = sh(["git", "-C", str(stack.dir), "status", "--porcelain", "--untracked-files=all", "--", "."])
        rc, when, _ = sh(["git", "-C", str(stack.dir), "log", "-1", "--format=%ct"])
    except ToolError:
        return None
    return {
        "branch": branch.strip() or "HEAD",
        "commit": commit.strip(),
        "dirty": len([line for line in status.splitlines() if line.strip()]),
        "committed_at": int(when.strip() or 0),
    }


def variant_vars(stack):
    """Mọi biến mà ít nhất một variant dùng: giá trị hiệu lực của chúng phải hiện ra ở status và cổng."""
    return sorted({key for spec in stack.variants.values() for key in spec["env"]})


def active_variants(stack):
    """Variant đang bật, tính theo giá trị hiệu lực (state > shell > .env), không chỉ theo state."""
    return [name for name, spec in stack.variants.items() if spec["env"] and all(netutil.env_value(stack, k) == v for k, v in spec["env"].items())]


def env_text(stack):
    """Biến của stack đáng nêu trong báo cáo: biến trong state, và biến của variant lấy từ shell hay .env."""
    from_dataset = set(stack.data["datasets"].get(stack.dataset, {}).get("env", {})) if stack.shared else set()
    entries = [
        "%s=%s%s" % (k, mask(v, k), " (của dataset `%s`)" % stack.dataset if k in from_dataset else "")
        for k, v in sorted(stack.overrides.items())
    ]
    for key in variant_vars(stack):
        if key not in stack.overrides:
            entries.append("%s=%s (từ %s)" % (key, mask(netutil.env_value(stack, key), key), "shell" if key in os.environ else ".env"))
    variants = active_variants(stack)
    return ", ".join(entries) + (" (variant %s)" % ", ".join(variants) if variants else "")


def variant_line(stack):
    """Dòng có sẵn ở cổng: vòng này chạy với variant nào, để bản lưu cổng tự mô tả."""
    if not stack.variants:
        return None
    active = active_variants(stack)
    return checks.line("variant", "variant", True, "đang bật: %s" % (", ".join(active) if active else "không variant nào"), blocking=False)


def data_state(stack):
    """Dữ liệu stack đang dùng: (mô tả, là dữ liệu test hay không)."""
    data = stack.data
    if not stack.shared:
        return "disposable · nguồn %s · tạo lại mỗi vòng bằng `reset`" % data["source"], True
    try:
        _, matched = checks.read_current(stack)
    except ToolError as e:
        return "shared · chưa đọc được dataset (%s)" % first_line(e.message), False
    spec = data["datasets"].get(matched)
    kind = "dữ liệu test" if spec and spec["test"] else "dữ liệu dev" if spec else "không nhận ra"
    text = "shared · đang ở dataset `%s` (%s) · dữ liệu test là `%s`" % (matched or "?", kind, stack.test_dataset())
    return text, bool(spec and spec["test"])


def code_lines(stack, found, code):
    """Stack có chạy đúng code của thư mục không: image cũ hơn commit, source mount từ đâu."""
    lines = []
    stale = []
    for c in found:
        built = c["state"] in ("running", "exited") and stack.services.get(c["service"], {}).get("build")
        if built and code and code["committed_at"]:
            created = epoch(image_created(c["image_id"]))
            if created and created < code["committed_at"]:
                stale.append(c["service"])
    if stale:
        lines.append("image của %s build trước commit HEAD (%s) → `up --build` để chạy code mới nhất" % (", ".join(sorted(set(stale))), ago(code["committed_at"])))
    binds = ["%s ← %s" % (c["service"], src) for c in found for kind, src, _ in c["mounts"] if kind == "bind" and c["state"] == "running"]
    if binds:
        lines.append("bind mount: " + ", ".join(binds[:8]) + (" …" if len(binds) > 8 else ""))
    return lines


def ports_text(c):
    return ", ".join("%s→%s" % pair for pair in c["ports"]) or "-"


def status(stack, as_json=False):
    found = lifecycle.containers(stack)
    order = {name: i for i, name in enumerate(stack.services)}
    found.sort(key=lambda c: (order.get(c["service"], len(order)), c["name"]))
    code = git_code(stack)
    data_text, is_test = data_state(stack)
    ready = is_test and not lifecycle.pending(stack, stack.active())
    if as_json:
        emit(
            json.dumps(
                {
                    "stack": {
                        "name": stack.name,
                        "dir": str(stack.dir),
                        "project": stack.project,
                        "manifest": str(stack.manifest),
                        "data_mode": stack.data["mode"],
                        "source": stack.data["source"],
                        "dataset": stack.dataset,
                    },
                    "code": code,
                    "data_is_test": is_test,
                    "overrides": stack.overrides,
                    "env": {key: netutil.env_value(stack, key) for key in variant_vars(stack)},
                    "variants": active_variants(stack),
                    "ready": ready,
                    "containers": found,
                    "apps": [{"service": s, "url": app_url(stack, s), "health": a["health"]} for s, a in stack.apps.items()],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    emit("Stack:    %s (project %s) · %s" % (stack.name, stack.project, stack.dir))
    if code:
        emit("Code:     %s @ %s%s · commit gần nhất %s" % (code["branch"], code["commit"], " · %d file đổi chưa commit" % code["dirty"] if code["dirty"] else "", ago(code["committed_at"])))
    else:
        emit("Code:     thư mục stack không nằm trong repo git")
    for text in code_lines(stack, found, code):
        emit("          " + text)
    emit("Dữ liệu:  %s" % data_text)
    if env_text(stack):
        emit("Biến:     %s" % env_text(stack))
    emit()
    emit("%-12s %-10s %-10s %-16s %s" % ("SERVICE", "STATE", "HEALTH", "PORTS", "GROUP"))
    grouped = lifecycle.by_service(stack, found)
    for service in stack.services:
        groups = ",".join(stack.groups_of(service))
        if service not in stack.active() and service not in grouped:
            continue
        mine = grouped.get(service)
        if not mine:
            emit("%-12s %-10s %-10s %-16s %s" % (service, "tắt" if service in stack.active() else "profile", "-", "-", groups))
            continue
        for c in mine:
            emit("%-12s %-10s %-10s %-16s %s" % (service, c["state"], (c["health"] or "none") if c["state"] == "running" else "-", ports_text(c), groups))
    if stack.apps:
        emit()
        for service, app in stack.apps.items():
            emit("App:      %s → %s (health %s)" % (service, app_url(stack, service), app["health"]))
    emit()
    emit("Sẵn sàng: %s" % ("có — chạy `tools/stack %s gate` để kiểm cô lập" % stack.name if ready else "chưa"))
    return 0


def app_url(stack, service):
    try:
        return netutil.resolve(stack, stack.apps[service]["url"], service)
    except ToolError as e:
        return first_line(e.message)


def info(stack):
    emit("Stack:    %s — %s" % (stack.name, stack.description or "(chưa có mô tả)"))
    emit("Thư mục:  %s · project %s · compose %s" % (stack.dir, stack.project, ", ".join(str(f.name) for f in stack.files) or "(mặc định của Compose)"))
    emit("Lệnh:     tools/stack %s <lệnh>" % stack.name)
    data = stack.data
    emit("Dữ liệu:  %s · nguồn %s%s" % (data["mode"], data["source"], " · volume %s" % ", ".join(data["volumes"]) if data["volumes"] else ""))
    for step in data["reset"]:
        item("reset: %s" % (step.get("name") or "%s %s" % (step["kind"], step[step["kind"]])))
    if data["mode"] == "shared":
        for name, spec in data["datasets"].items():
            item("dataset `%s`%s: %s" % (name, " (test)" if spec["test"] else " (dev)", spec["description"]))
    order = [", ".join(stack.before_gate()) or "không có"] + ["nhóm %s (%s)" % (g, ", ".join(stack.group(g))) for g in ("worker", "app") if stack.group(g)]
    emit("Nhóm:     bật theo thứ tự %s" % " → cổng → ".join(order))
    for group, members in stack.groups.items():
        item("%-10s %s" % (group, ", ".join(members)))
    for service, app in stack.apps.items():
        item("app %-8s %s · health %s" % (service, app["url"], app["health"]))
    required = stack.gate_services if stack.gate_services is not None else ["infra"]
    names = ["data", "services (%s)" % " ".join(required)] + [c["name"] for c in data["verify"] + stack.checks]
    emit("Cổng:     %s" % ", ".join(names))
    for name, variant in stack.variants.items():
        item("variant %-10s %s → %s" % (name, variant["description"], ", ".join("%s=%s" % kv for kv in sorted(variant["env"].items()))))
    for name, command in stack.commands.items():
        item("lệnh `run %s`%s" % (name, ": " + command["description"] if command["description"] else ""))
    for point in stack.observe:
        if point["kind"] == "url":
            detail = point["url"]
        else:
            where = point.get("service") or (stack.db.get("service") if point["kind"] == "sql" else "")
            query = next((str(point[k]) for k in ("sql", "command", "shell", "var") if k in point), "")
            detail = "%s: %s %s" % (where, point["kind"], query)
        item("quan sát %-10s %s%s" % (point["name"], detail, " — %s" % point["note"] if point.get("note") else ""))
    if stack.accounts:
        emit("Tài khoản: %s" % stack.accounts)
    return 0


def reset(stack, fresh=False, assume_yes=False):
    t0 = time.time()
    lifecycle.ensure_built(stack, stack.before_gate())
    if fresh and stack.shared:
        raise ToolError("`--fresh` chỉ dùng cho stack disposable: xoá volume của instance dùng chung là xoá cả dữ liệu dev.", 2)
    if fresh and not stack.data["volumes"]:
        raise ToolError("`--fresh` cần khai báo `data.volumes` trong manifest.", 2)
    if stack.shared:
        readable_dataset(stack)
        _, matched = checks.read_current(stack)
        if not (matched and stack.data["datasets"].get(matched, {}).get("test")):
            raise ToolError(
                "Stack đang ở dữ liệu `%s`: không tạo lại ở đây. Chạy `tools/stack %s switch %s --yes` trước."
                % (matched or "?", stack.name, stack.test_dataset()),
                1,
            )
        confirm("Tạo lại dữ liệu test `%s` trên instance dùng chung với dữ liệu dev?" % matched, assume_yes)
    heading("Tạo lại dữ liệu test")
    run_hook(stack, "reset", "before")
    lifecycle.stop(stack, late(stack))
    wipe = [{"kind": "volume", "volume": ["*"], "name": "xoá volume dữ liệu test"}] if fresh else []
    if not wipe and stack.before_gate():
        lifecycle.start(stack, stack.before_gate(), quiet=True)
    run_steps(stack, wipe + stack.data["reset"])
    lines = [checks.run(stack, c) for c in stack.data["verify"]]
    checks.show(lines)
    run_hook(stack, "reset", "after")
    if checks.blocked(lines):
        raise ToolError("Dữ liệu nền chưa đúng sau khi tạo lại: sửa bước reset hoặc phép kiểm tra, rồi chạy `tools/stack %s reset`." % stack.name, 1)
    ok("reset", "nguồn %s · %s" % (stack.data["source"], since(t0)))
    return 0


def gate(stack, as_json=False):
    lines = [checks.data_line(stack), checks.services_line(stack)]
    for check in stack.data["verify"] + stack.checks:
        lines.append(checks.run(stack, check))
    lines.append(checks.state_line(stack))
    lines.append(variant_line(stack))
    lines = [entry for entry in lines if entry]
    failed = checks.blocked(lines)
    if as_json:
        emit(json.dumps({"stack": stack.name, "ok": not failed, "lines": lines}, ensure_ascii=False, indent=2))
    else:
        checks.show(lines)
        if failed:
            warn("Cổng: BỊ CHẠN ở %d/%d dòng. Chưa đạt thì không bật worker, không chạy case ghi." % (len(failed), len(lines)))
        else:
            ok("cổng", "đạt %d/%d dòng" % (len(lines), len(lines)))
    return 1 if failed else 0


def switch(stack, dataset, assume_yes=False, quiet=False):
    if not stack.shared:
        raise ToolError("Stack `%s` chỉ có một bộ dữ liệu dùng-xong-bỏ: không có gì để chuyển." % stack.name, 2)
    if dataset not in stack.data["datasets"]:
        raise ToolError("Không có dataset `%s`. Có: %s" % (dataset, ", ".join(stack.data["datasets"])), 2)
    readable_dataset(stack)
    _, matched = checks.read_current(stack)
    if matched == dataset and stack.dataset == dataset:
        if not quiet:
            ok("switch", "stack đã ở dataset `%s`" % dataset)
        return 0
    spec = stack.data["datasets"][dataset]
    current = stack.data["datasets"].get(matched)
    leaving_dev = bool(current and not current["test"])
    confirm(
        ("Stack đang ở dữ liệu dev `%s`" % matched if leaving_dev else "Stack ở dataset `%s`" % (matched or "?")) + " → chuyển sang `%s` (%s)?" % (dataset, spec["description"] or "không có mô tả"),
        assume_yes,
    )
    lifecycle.stop(stack, late(stack))
    overrides = dict(stack.overrides)
    overrides.update(spec["env"])
    state.save(stack.project, overrides, dataset)
    stack.overrides, stack.dataset = overrides, dataset
    lifecycle.recreate(stack)
    if stack.before_gate():
        lifecycle.start(stack, stack.before_gate(), quiet=True)
    _, matched = checks.read_current(stack)
    if matched != dataset:
        raise ToolError("Đã ghi state `%s` nhưng stack vẫn báo `%s`. Xem `tools/stack %s status` và log của service." % (dataset, matched or "?", stack.name), 1)
    if not quiet:
        ok("switch", "dataset `%s` (%s)" % (dataset, "dữ liệu test" if spec["test"] else "dữ liệu dev"))
    return 0


def up(stack, build_now=False, assume_yes=False, do_warm=True, timeout=None):
    """Bước 3–6 của một vòng: build nếu cần → chuyển dữ liệu test → tạo lại dữ liệu → cổng → worker → app → warm."""
    t0 = time.time()
    heading("Vòng dựng stack: %s" % stack.name)
    if stack.shared:
        confirm("Vòng này tạo lại dữ liệu test `%s` trên instance dùng chung với dữ liệu dev" % stack.test_dataset(), assume_yes)
    run_hook(stack, "up", "before")
    if build_now or stack.build_on_up or lifecycle.missing_images(stack):
        lifecycle.build(stack, stream=TTY or stack.verbose)
    if stack.shared:
        readable_dataset(stack)
        _, matched = checks.read_current(stack)
        usable = matched in stack.data["datasets"] and stack.data["datasets"][matched]["test"]
        if not usable or stack.dataset != matched:
            switch(stack, matched if usable else stack.test_dataset(), assume_yes=True, quiet=True)
    reset(stack, assume_yes=True)
    heading("Cổng")
    if gate(stack):
        raise ToolError("Cổng chặn vòng này: sửa đúng dòng FAIL rồi chạy lại `tools/stack %s up`." % stack.name, 1)
    for group in ("worker", "app"):
        if stack.group(group):
            lifecycle.start(stack, [group], timeout=timeout)
    ready, urls = warm(stack) if do_warm else (True, {})
    run_hook(stack, "up", "after")
    heading("Stack %s để chạy test" % ("sẵn sàng" if ready else "đã bật nhưng có app chưa trả lời"))
    item("Dữ liệu:  đã tạo lại trong vòng · nguồn %s" % stack.data["source"])
    item("Đang bật: %s" % (", ".join("%s %s" % (s, lifecycle.label(*lifecycle.state_of(stack, s))) for s in stack.active())))
    for service, url in urls.items():
        item("App:      %s → %s" % (service, url))
    if env_text(stack):
        item("Biến:     %s" % env_text(stack))
    item("Thời gian: %s" % since(t0))
    item("Tiếp:     chạy test theo .claude/skills/tester/rules/execution.md; `tools/stack %s gate --json` để lưu kết quả cổng." % stack.name)
    if not ready:
        raise ToolError("Có app chưa trả lời sau khi bật. Xem `tools/stack %s logs <service>`." % stack.name, 1)
    return 0


def poll(url, expect, limit):
    """Gửi request liên tục tới khi status khớp. Trả status, hoặc None nếu quá giờ."""
    t0 = time.time()
    while True:
        try:
            status, _ = netutil.request(url, timeout=3)
            if netutil.status_matches(expect, status):
                return status
        except OSError:
            pass
        except ValueError:
            raise ToolError("URL không hợp lệ: %s" % url, 2)
        if time.time() - t0 > limit:
            return None
        time.sleep(1)


def warm(stack, names=(), timeout=None):
    """Chờ từng app trả 2xx–4xx. Trả (đạt hết chưa, {service: url})."""
    ready, urls = True, {}
    for service in lifecycle.expand(stack, names) if names else list(stack.apps):
        app = stack.apps.get(service)
        if not app:
            continue
        t0 = time.time()
        url = netutil.resolve(stack, app["url"], service)
        health = app["health"]
        target = health if "://" in health else urljoin(url.rstrip("/") + "/", health.lstrip("/"))
        status = poll(target, app["expect"], app["timeout"] or timeout or WARM)
        if status is None:
            ready = False
            bad("warm", "%s → %s: chưa trả %s sau %s" % (service, target, app["expect"], since(t0)))
        else:
            ok("warm", "%s → %s (HTTP %s, %s)" % (service, url, status, since(t0)))
        urls[service] = url
    return ready, urls


def set_env(stack, pairs=(), unset=(), variants=(), reset_all=False):
    """Ghi biến vào state. Thiếu mọi tuỳ chọn thì chỉ in state hiện tại."""
    pairs, unset, variants = pairs or [], unset or [], variants or []
    if not (pairs or unset or variants or reset_all):
        item("Biến trong state: %s" % (", ".join("%s=%s" % (k, mask(v, k)) for k, v in sorted(stack.overrides.items())) or "(không có: stack dùng .env và mặc định của compose)"))
        item("Giá trị hiệu lực: %s" % (env_text(stack) or "(không có biến của variant)"))
        item("Đổi bằng --env KEY=VALUE, --variant TÊN, --unset KEY hoặc --default; xem tools/stack env --help.")
        return 0
    before = dict(stack.overrides)
    overrides = {} if reset_all else dict(stack.overrides)
    for name in variants:
        if name not in stack.variants:
            raise ToolError("Không có variant `%s`. Có: %s" % (name, ", ".join(stack.variants) or "không có"), 2)
        overrides.update(stack.variants[name]["env"])
    overrides.update(state.parse_pairs(pairs))
    for key in unset:
        overrides.pop(key, None)
    if stack.shared and stack.dataset:
        overrides.update(stack.data["datasets"][stack.dataset]["env"])
    state.save(stack.project, overrides, stack.dataset)
    stack.overrides = overrides
    item("Biến trong state: %s" % (", ".join("%s=%s" % (k, mask(v, k)) for k, v in sorted(stack.overrides.items())) or "(không có, dùng mặc định)"))
    item("Giá trị hiệu lực: %s" % (env_text(stack) or "(không có biến của variant)"))
    if overrides != before:
        item("Container nhận cấu hình mới ở lệnh `up` hoặc `start` tiếp theo.")
    return 0


def exec_cmd(stack, service, argv, env=None, user=None):
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    args = ["exec"] + ([] if interactive else ["-T"])
    for key, value in (env or {}).items():
        args += ["-e", "%s=%s" % (key, value)]
    if user:
        args += ["--user", user]
    rc, _, _ = stack.compose.call(args + [service] + argv, capture=False, check=False)
    return rc


def logs(stack, service, tail_n, follow):
    if service not in stack.services:
        raise ToolError("Không có service `%s`. Service: %s" % (service, ", ".join(stack.services)), 2)
    args = ["logs", "--no-color", "--tail", str(tail_n)] + (["--follow"] if follow else []) + [service]
    _, _, _ = stack.compose.call(args, capture=False, check=False)
    return 0
