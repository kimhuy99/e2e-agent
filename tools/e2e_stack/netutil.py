"""HTTP và placeholder trong URL.

Placeholder được thay khi chạy: `{port}` hoặc `{port:5432}` (cổng host của service đang nói tới),
`{ten-service.port}` hay `{ten-service.port:8025}` (cổng host của service khác),
`{env:TEN}` hay `{env:TEN:-mac-dinh}` (biến của stack: shell > .env).
"""

import os
import re
from http.client import HTTPConnection, HTTPSConnection
from urllib.parse import urlsplit

from .docker import project_containers
from .ui import ToolError

PATTERN = re.compile(r"\{env:([A-Za-z_]\w*)(?::-([^}]+))?\}|\{([\w-]*?)\.?port(?::(\d+))?\}")


def env_files_values(stack):
    values = {}
    for path in stack.env_files:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def env_value(stack, name, default=""):
    """Giá trị một biến của stack theo thứ tự ưu tiên: biến của dataset đang chọn > shell > env file."""
    if name in stack.dataset_env:
        return stack.dataset_env[name]
    if name in os.environ:
        return os.environ[name]
    return env_files_values(stack).get(name, default)


def host_ports(stack, service):
    """[(cổng trong container, cổng host)]: đọc từ container đang chạy, không có thì từ compose file."""
    running = [c for c in project_containers(stack.project) if c["service"] == service and c["state"] == "running"]
    ports = running[0]["ports"] if running else stack.services.get(service, {}).get("ports", [])
    return [(target, int(published) if str(published).isdigit() else str(published)) for target, published in ports]


def host_port(stack, service, target=None):
    ports = host_ports(stack, service)
    for candidate, published in ports:
        if published and (target is None or candidate == target):
            return published
    known = ", ".join("%s→%s" % pair for pair in ports) or "không có"
    raise ToolError("Service `%s` không mở cổng %s ra máy host (có: %s)." % (service, target or "nào", known))


def resolve(stack, text, service=None):
    """Thay placeholder trong một URL hoặc chuỗi."""

    def swap(match):
        env, default, owner, target = match.groups()
        if env:
            return env_value(stack, env, default or "")
        owner = owner or service
        if not owner:
            raise ToolError("`{port}` cần biết service: viết `{ten-service.port}`.")
        return str(host_port(stack, owner, int(target) if target else None))

    return PATTERN.sub(swap, str(text))


def has_placeholder(text):
    return bool(PATTERN.search(str(text)))


def request(url, method="GET", headers=None, body=None, timeout=5):
    """Trả (status, body). Không theo redirect; 4xx, 5xx không ném lỗi."""
    parts = urlsplit(url)
    cls = HTTPSConnection if parts.scheme == "https" else HTTPConnection
    conn = cls(parts.hostname, parts.port, timeout=timeout)
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    try:
        conn.request(method, target, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def status_matches(expect, status):
    """`"200-399"`, `"200"`, `"200, 301"`, `"2xx"`, list, hoặc `any`."""
    if expect in (None, "", "any", "*"):
        return True
    options = expect if isinstance(expect, list) else [x.strip() for x in str(expect).split(",")]
    for option in options:
        if "-" in option:
            low, _, high = option.partition("-")
            if low.isdigit() and high.isdigit() and int(low) <= status <= int(high):
                return True
        elif option.lower().endswith("xx"):
            if str(status).startswith(option[0]):
                return True
        elif option.lstrip("!=").isdigit():
            if option.startswith("!"):
                if status != int(option[1:]):
                    return True
            elif status == int(option):
                return True
    return False


def json_get(data, path):
    """Đọc `a.b.0.c` trong JSON; thiếu thì trả `MISSING`."""
    current = data
    for key in path.split(".") if isinstance(path, str) else list(path):
        if isinstance(current, dict) and str(key) in current:
            current = current[str(key)]
        elif isinstance(current, list) and str(key).isdigit() and int(key) < len(current):
            current = current[int(key)]
        else:
            return MISSING
    return current


class _Missing:
    def __repr__(self):
        return "<thiếu>"


MISSING = _Missing()
