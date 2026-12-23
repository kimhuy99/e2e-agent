"""Chạy `docker` và `docker compose`; đọc trạng thái container của một compose project."""

import json
import os
import shlex
import subprocess

from .ui import ToolError, doing


def decode(raw):
    return raw.decode("utf-8", "replace") if raw else ""


def tail(text, n=25):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return "\n".join(lines[-n:])


def sh(argv, cwd=None, env=None, timeout=None):
    """Chạy một lệnh, bắt output. Trả (rc, stdout, stderr)."""
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except FileNotFoundError:
        raise ToolError("Không thấy lệnh `%s` trên máy này." % argv[0])
    except subprocess.TimeoutExpired:
        raise ToolError("Lệnh quá thời gian %ss: %s" % (timeout, " ".join(argv[:5])), 1)
    return p.returncode, decode(p.stdout), decode(p.stderr)


class Compose:
    """`docker compose` theo manifest: project, compose file, env file, profile."""

    def __init__(self, stack):
        self.stack = stack

    def argv(self, args=()):
        s = self.stack
        argv = ["docker", "compose"]
        if s.project:
            argv += ["-p", s.project]
        argv += ["--project-directory", str(s.dir)]
        for path in s.files:
            argv += ["-f", str(path)]
        for path in s.env_files:
            argv += ["--env-file", str(path)]
        for profile in s.profiles:
            argv += ["--profile", profile]
        return argv + list(args)

    def env(self):
        env = dict(os.environ)
        env.update(self.stack.dataset_env)
        return env

    def call(self, args=(), capture=True, timeout=None, check=True):
        """`capture=True`: giữ output để xử lý, trả (rc, stdout, stderr).
        `capture=False`: output đi thẳng ra terminal, trả (rc, "", "")."""
        argv = self.argv(args)
        if self.stack.verbose:
            doing(" ".join(shlex.quote(a) for a in argv))
        if capture:
            rc, out, err = sh(argv, cwd=str(self.stack.dir), env=self.env(), timeout=timeout)
        else:
            try:
                rc = subprocess.run(argv, cwd=str(self.stack.dir), env=self.env()).returncode
            except KeyboardInterrupt:
                raise
            except FileNotFoundError:
                raise ToolError("Không thấy lệnh `docker` trên máy này.")
            out = err = ""
        if check and rc:
            what = "docker compose " + " ".join(shlex.quote(a) for a in args)
            log = tail(err or out) if capture else ""
            raise ToolError("Lệnh thất bại (mã %s): %s%s" % (rc, what, "\n" + log if log else ""), 1)
        return rc, out, err


def read_compose_file(path):
    """Docker Compose đọc một file YAML và trả JSON, không nội suy biến (`$` giữ nguyên)."""
    return sh(["docker", "compose", "-f", str(path), "--project-directory", str(path.parent), "config", "--no-interpolate", "--format", "json"])


def versions():
    """Phiên bản Docker Engine và Compose; ToolError khi không dùng được."""
    rc, engine, err = sh(["docker", "version", "--format", "{{.Server.Version}}"])
    if rc:
        raise ToolError("Không nối được Docker daemon: %s" % tail(err, 3))
    rc, compose, err = sh(["docker", "compose", "version", "--short"])
    if rc:
        raise ToolError("Không có Docker Compose v2 (`docker compose`): %s" % tail(err, 3))
    return engine.strip(), compose.strip()


def normalize(raw):
    """Một container từ `docker inspect` → dict đủ dùng."""
    cfg, state = raw.get("Config") or {}, raw.get("State") or {}
    labels = cfg.get("Labels") or {}
    env = {}
    for pair in cfg.get("Env") or []:
        key, _, value = pair.partition("=")
        env[key] = value
    ports = []
    for binding, published in sorted(((k, v) for k, v in ((raw.get("NetworkSettings") or {}).get("Ports") or {}).items())):
        for item in published or []:
            number = int(item.get("HostPort") or 0)
            entry = (int(binding.split("/")[0]), number)
            if number and entry not in ports:
                ports.append(entry)
    health = (state.get("Health") or {}).get("Status") or ""
    return {
        "service": labels.get("com.docker.compose.service", "?"),
        "oneoff": labels.get("com.docker.compose.oneoff") == "True",
        "name": raw.get("Name", "").lstrip("/"),
        "id": raw.get("Id", "")[:12],
        "state": (state.get("Status") or "").lower(),
        "health": health.lower(),
        "exit_code": state.get("ExitCode"),
        "started_at": state.get("StartedAt"),
        "image_id": raw.get("Image", ""),
        "image": cfg.get("Image", ""),
        "env": env,
        "ports": ports,
        "mounts": [(m.get("Type"), m.get("Source") or m.get("Name"), m.get("Destination")) for m in raw.get("Mounts") or []],
        "config_hash": labels.get("com.docker.compose.config-hash", ""),
    }


def project_containers(project):
    """Mọi container của project, kể cả đã dừng; bỏ container một lần của `compose run`."""
    rc, out, err = sh(["docker", "ps", "-aq", "--filter", "label=com.docker.compose.project=" + project])
    if rc:
        raise ToolError("Không đọc được container của project `%s`: %s" % (project, tail(err, 3)))
    ids = out.split()
    if not ids:
        return []
    rc, out, err = sh(["docker", "inspect"] + ids)
    if rc:
        raise ToolError("`docker inspect` thất bại: %s" % tail(err, 3))
    return [c for c in map(normalize, json.loads(out)) if not c["oneoff"]]


def image_created(image_id):
    """Thời điểm tạo image theo Docker; rỗng nếu không đọc được."""
    rc, out, _ = sh(["docker", "image", "inspect", image_id, "--format", "{{.Created}}"])
    return out.strip() if not rc else ""
