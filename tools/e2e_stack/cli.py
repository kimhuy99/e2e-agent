"""Giao diện dòng lệnh: `tools/stack [stack] <lệnh> [tuỳ chọn]`."""

import argparse
import os
import sys

from . import actions, lifecycle, manifest, report, state
from . import schema as S
from .docker import sh, versions
from .steps import run as run_steps
from .ui import TTY, ToolError, bad, confirm, emit, item, ok

HELP = """tools/stack — dựng stack dev trên Docker cho vòng E2E

Dùng:
  tools/stack <lệnh> [tuỳ chọn]             stack mặc định của repo (sample)
  tools/stack <stack> <lệnh> [tuỳ chọn]     <stack>: thư mục chứa e2e-stack.yml, hoặc tên trong tools/stacks/
  tools/stack <stack> <lệnh> --help         tuỳ chọn của một lệnh

Một vòng E2E:
  up        build nếu cần → tạo lại dữ liệu test → cổng → worker → app → warm
  gate      cổng: mỗi dòng một phép kiểm tra; FAIL là bị chặn (mã thoát 1)
  reset     tạo lại dữ liệu test      start, stop [infra|worker|app|service]
  status    stack đang chạy gì, trên dữ liệu nào
  report    báo cáo HTML của vòng, dựng từ round.json trong thư mục vòng

Tài liệu: tools/README.md"""

COMMANDS = S.COMMANDS


def make(name, help, *flags):
    """Parser của một lệnh. Mỗi cờ là `("--ten", {...})`, hoặc `("--ten",)` theo sau là dict."""
    parser = argparse.ArgumentParser(prog="tools/stack <stack> " + name, description=help)
    pending = None
    for flag in flags:
        if isinstance(flag, dict):
            parser.add_argument(*pending, **flag)
            pending = None
        elif flag and isinstance(flag[-1], dict):
            parser.add_argument(*flag[:-1], **flag[-1])
        else:
            pending = flag
    return parser


ENV_OPTIONS = (
    ("--variant", {"action": "append", "metavar": "NAME", "help": "ghi biến của variant vào state (lặp lại được)"}),
    ("--env", "-e", {"action": "append", "metavar": "KEY=VALUE", "help": "ghi một biến compose vào state; KEY= để gỡ"}),
    ("--unset", {"action": "append", "metavar": "KEY", "help": "gỡ một biến khỏi state"}),
    ("--default", {"action": "store_true", "help": "xoá mọi biến trong state trước khi áp dụng tuỳ chọn khác"}),
)


def parsers():
    wait = {"type": int, "metavar": "GIÂY", "help": "chờ tối đa bao nhiêu giây cho service healthy (mặc định %d)" % lifecycle.WAIT}
    return {
        "status": make("status", "Stack đang chạy gì, trên dữ liệu nào.", ("--json",), {"action": "store_true", "help": "xuất JSON"}),
        "info": make("info", "Thẻ stack: nhóm, app, dữ liệu, cổng, variant, điểm quan sát."),
        "doctor": make("doctor", "Kiểm Python, Docker, Compose, git, manifest và thư mục state của stack."),
        "build": make(
            "build",
            "Build image và tạo container (không bật). Chạy lần đầu trên máy, hoặc sau khi đổi compose, env, Dockerfile.",
            ("services",), {"nargs": "*", "metavar": "SERVICE", "help": "chỉ build các service này"},
            ("--pull",), {"action": "store_true", "help": "kéo lại image nền trước khi build"},
            ("--no-cache",), {"action": "store_true", "help": "build lại từ đầu, không dùng layer cũ"},
        ),
        "up": make(
            "up",
            "Một lệnh cho bước dựng stack của vòng: build nếu cần → dữ liệu test → cổng → worker → app → warm. Luôn tạo lại dữ liệu.",
            ("--build",), {"action": "store_true", "help": "build lại image trước, kể cả khi container đã có"},
            ("--yes",), {"action": "store_true", "help": "không hỏi (bắt buộc khi không có terminal và stack dùng chung instance)"},
            ("--no-warm",), {"action": "store_true", "help": "bỏ bước chờ app trả lời"},
            ("--timeout",), dict(wait, help="chờ tối đa bao nhiêu giây cho service healthy và cho app trả lời"),
            *ENV_OPTIONS,
        ),
        "start": make(
            "start",
            "Bật nhóm hoặc service; tạo lại container có cấu hình đã đổi. Không build lại image.",
            ("names",), {"nargs": "*", "metavar": "NHÓM|SERVICE", "help": "infra, worker, app, tên nhóm khác, hoặc tên service; bỏ trống là cả stack"},
            ("--no-wait",), {"action": "store_true", "help": "không chờ healthy"},
            ("--timeout",), wait,
            *ENV_OPTIONS,
        ),
        "stop": make("stop", "Tắt nhóm hoặc service; dữ liệu giữ nguyên.", ("names",), {"nargs": "*", "metavar": "NHÓM|SERVICE"}),
        "reset": make(
            "reset",
            "Tạo lại dữ liệu test theo manifest, rồi kiểm dữ liệu nền. Stack dùng chung instance chỉ tạo lại được khi đang ở dữ liệu test.",
            ("--fresh",), {"action": "store_true", "help": "stack disposable: xoá volume dữ liệu test trước, tạo lại từ trống"},
            ("--yes",), {"action": "store_true", "help": "không hỏi"},
        ),
        "switch": make(
            "switch",
            "Stack dùng chung instance: chuyển sang dataset khác (ghi state, tạo lại hạ tầng, rồi kiểm lại).",
            ("dataset",), {"metavar": "DATASET", "help": "tên dataset trong manifest"},
            ("--yes",), {"action": "store_true", "help": "không hỏi (bắt buộc khi không có terminal)"},
        ),
        "gate": make("gate", "Cổng: stack khỏe và cô lập. Mã thoát 1 là bị chặn.", ("--json",), {"action": "store_true", "help": "xuất JSON"}),
        "warm": make(
            "warm",
            "Chờ từng app trả 2xx–4xx.",
            ("names",), {"nargs": "*", "metavar": "APP", "help": "chỉ các app này; bỏ trống là tất cả"},
            ("--timeout",), {"type": int, "metavar": "GIÂY", "help": "chờ tối đa bao nhiêu giây cho mỗi app (mặc định %d)" % actions.WARM},
        ),
        "logs": make(
            "logs",
            "Xem log của một service. Mặc định in 150 dòng cuối rồi thoát, không theo dõi.",
            ("service",), {"metavar": "SERVICE"},
            ("--tail",), {"type": int, "default": 150, "metavar": "N", "help": "số dòng cuối"},
            ("-f", "--follow"), {"action": "store_true", "help": "theo dõi tiếp (chạy mãi)"},
        ),
        "exec": make(
            "exec",
            "Chạy một lệnh trong container đang chạy. VD: tools/stack sample exec db -- psql -U sample -d sample -At",
            ("service",), {"metavar": "SERVICE"},
            ("command",), {"nargs": argparse.REMAINDER, "metavar": "-- LỆNH"},
            ("--env", "-e"), {"action": "append", "metavar": "KEY=VALUE", "help": "biến cho lệnh"},
            ("--user", "-u"), {"metavar": "USER"},
        ),
        "run": make("run", "Chạy một lệnh tuỳ chỉnh khai báo trong manifest (`commands`).", ("name",), {"metavar": "TÊN"}),
        "env": make(
            "env",
            "Xem hoặc đổi biến ghi trong state của stack. Container nhận ở lệnh `up` hoặc `start` kế tiếp.",
            *ENV_OPTIONS,
        ),
        "down": make(
            "down",
            "Tắt và gỡ container; image và volume còn nguyên.",
            ("--volumes",), {"action": "store_true", "help": "gỡ luôn volume dữ liệu test đã khai báo (stack disposable)"},
            ("--yes",), {"action": "store_true", "help": "không hỏi"},
        ),
        "report": make(
            "report",
            "Dựng báo cáo HTML của một vòng E2E từ round.json và kết quả các lần chạy trong thư mục vòng; chép bản mới nhất vào e2e-results/latest/.",
            ("round",), {"nargs": "?", "metavar": "VÒNG", "help": "thư mục vòng hoặc tên vòng (round-…); bỏ trống là vòng mới nhất có round.json"},
            ("--open",), {"action": "store_true", "help": "mở báo cáo bằng trình duyệt mặc định sau khi dựng"},
        ),
    }


def cmd_status(stack, o):
    return actions.status(stack, o.json)


def cmd_info(stack, o):
    return actions.info(stack)


def cmd_report(stack, o):
    return report.run(stack, o.round, do_open=o.open)


def cmd_build(stack, o):
    actions.run_hook(stack, "build", "before")
    lifecycle.build(stack, o.services, o.pull, o.no_cache, stream=True if TTY or stack.verbose else None)
    actions.run_hook(stack, "build", "after")
    return 0


def cmd_up(stack, o):
    if o.default or o.env or o.unset or o.variant:
        actions.set_env(stack, o.env, o.unset, o.variant, o.default)
    return actions.up(stack, build_now=o.build, assume_yes=o.yes, do_warm=not o.no_warm, timeout=o.timeout)


def cmd_start(stack, o):
    if o.default or o.env or o.unset or o.variant:
        actions.set_env(stack, o.env, o.unset, o.variant, o.default)
    waiting = lifecycle.start(stack, o.names, wait=not o.no_wait, timeout=o.timeout)
    return 1 if waiting else 0



def cmd_stop(stack, o):
    stopped = lifecycle.stop(stack, o.names)
    ok("stop", "đã tắt %s" % ", ".join(stopped) if stopped else "không gì đang chạy")
    return 0


def cmd_reset(stack, o):
    return actions.reset(stack, fresh=o.fresh, assume_yes=o.yes)


def cmd_switch(stack, o):
    return actions.switch(stack, o.dataset, assume_yes=o.yes)


def cmd_gate(stack, o):
    return actions.gate(stack, as_json=o.json)


def cmd_warm(stack, o):
    ready, _ = actions.warm(stack, o.names, timeout=o.timeout)
    return 0 if ready else 1


def cmd_logs(stack, o):
    return actions.logs(stack, o.service, o.tail, o.follow)


def cmd_exec(stack, o):
    command = o.command[1:] if o.command[:1] == ["--"] else o.command
    if not command:
        raise ToolError("Thiếu lệnh chạy trong container. VD: tools/stack %s exec %s -- sh" % (stack.name, o.service), 2)
    return actions.exec_cmd(stack, o.service, command, state.parse_pairs(o.env or []), o.user)


def cmd_run(stack, o):
    command = stack.commands.get(o.name)
    if not command:
        raise ToolError("Manifest không có lệnh `%s`. Có: %s" % (o.name, ", ".join(stack.commands) or "không có"), 2)
    run_steps(stack, command["steps"], "Lệnh `%s`%s" % (o.name, ": " + command["description"] if command["description"] else ""))
    return 0


def cmd_env(stack, o):
    return actions.set_env(stack, o.env, o.unset, o.variant, o.default)


def cmd_down(stack, o):
    if o.volumes and not stack.shared and stack.data["volumes"]:
        confirm("Gỡ volume dữ liệu test (%s) của stack `%s`?" % (", ".join(stack.data["volumes"]), stack.name), o.yes)
    removed = lifecycle.down(stack, o.volumes)
    ok("down", "đã gỡ container" + (" · đã xoá volume %s" % ", ".join(removed) if removed else ""))
    item("Image còn nguyên. Bật lại: tools/stack %s up" % stack.name)
    return 0


def cmd_doctor(stack, o):
    good = True

    def report(name, passed, detail):
        nonlocal good
        good = good and passed
        (ok if passed else bad)(name, detail)

    report("python", sys.version_info >= (3, 8), sys.version.split()[0])
    try:
        engine, compose = versions()
    except ToolError as e:
        report("docker", False, e.message)
    else:
        parts = tuple(int(x) for x in compose.split(".")[:2] if x.isdigit())
        report("docker", parts >= (2, 20), "engine %s · compose %s" % (engine, compose))
    rc, out, _ = sh(["git", "--version"])
    report("git", rc == 0, out.strip() or "không có: phần `Code` của status sẽ trống")
    report("manifest", True, "%s · %d service · project %s" % (stack.manifest, len(stack.services), stack.project))
    try:
        state.save(stack.project, stack.overrides, stack.dataset)
    except ToolError as e:
        report("state", False, e.message)
    else:
        report("state", True, str(state.path(stack.project)))
    return 0 if good else 1


def cmd_list():
    found = manifest.find_manifests()
    if not found:
        emit("Chưa có stack nào được khai báo (thư mục chứa e2e-stack.yml, hoặc tools/stacks/*.yml).")
    for name, path in found.items():
        item("%-12s %s%s" % (name, path, "  (mặc định)" if name == manifest.DEFAULT_TARGET else ""))
    return 0


HANDLERS = {name: globals()["cmd_" + name] for name in COMMANDS}


def dispatch(argv):
    verbose = False
    while argv and argv[0] in ("--verbose", "-v"):
        verbose, argv = True, argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        emit(HELP)
        return 0
    if argv[0] == "--version":
        from . import __version__

        emit("tools/stack " + __version__)
        return 0
    if argv[0] == "list":
        return cmd_list()
    if argv[0] in COMMANDS:
        target, rest = None, argv
    else:
        if len(argv) < 2:
            raise ToolError("Thiếu lệnh sau stack `%s`. Các lệnh: %s" % (argv[0], ", ".join(COMMANDS)), 2)
        target, rest = argv[0], argv[1:]
    name, args = rest[0], rest[1:]
    if name not in COMMANDS:
        raise ToolError("Không biết lệnh `%s`. Các lệnh: %s" % (name, ", ".join(COMMANDS)), 2)
    opts = parsers()[name].parse_args(args)
    stack = manifest.load(target, verbose=verbose)
    return HANDLERS[name](stack, opts)


def main(argv):
    try:
        return dispatch(argv)
    except ToolError as e:
        print("LỖI: " + e.message, file=sys.stderr)
        if e.hint:
            print("→ " + e.hint, file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        print("\nĐã ngắt.", file=sys.stderr)
        return 130
    except BrokenPipeError:  # output bị cắt bởi `head`, `tail`…: không phải lỗi
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        return 0
    except Exception as e:  # lỗi của chính tools: báo ngắn, traceback chỉ khi cần gỡ lỗi
        import traceback

        print("LỖI CỦA TOOLS: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        if os.environ.get("E2E_STACK_DEBUG"):
            traceback.print_exc()
        print("Chạy lại với E2E_STACK_DEBUG=1 để xem traceback, rồi báo lỗi này.", file=sys.stderr)
        return 2
