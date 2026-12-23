"""Manifest của stack: file `e2e-stack.yml` với đúng một khoá gốc `x-e2e`.

Docker Compose đọc file này (`config --no-interpolate`), nên không cần thư viện YAML ngoài:
`$` trong lệnh giữ nguyên để container tự mở rộng; anchor viết liền (`&ten`), không có khoảng trắng.
"""

import json
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

from . import schema as S
from . import state
from .docker import Compose, read_compose_file, tail
from .ui import ToolError

ROOT_KEY = "x-e2e"
MANIFEST = "e2e-stack.yml"
TOOLS = state.TOOLS
REPO = TOOLS.parent
DEFAULT_TARGET = "sample"
COMPOSE_DEFAULTS = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")


@dataclass
class Stack:
    name: str
    dir: Path
    manifest: Path
    files: list = field(default_factory=list)
    project: str = ""
    profiles: list = field(default_factory=list)
    env_files: list = field(default_factory=list)
    build_on_up: bool = False
    description: str = ""
    accounts: object = None
    data: dict = field(default_factory=dict)
    groups: OrderedDict = field(default_factory=OrderedDict)
    apps: OrderedDict = field(default_factory=OrderedDict)
    gate_services: list = field(default_factory=list)
    checks: list = field(default_factory=list)
    variants: dict = field(default_factory=dict)
    commands: dict = field(default_factory=dict)
    hooks: dict = field(default_factory=dict)
    observe: list = field(default_factory=list)
    db: dict = field(default_factory=dict)
    services: dict = field(default_factory=dict)
    volumes: dict = field(default_factory=dict)
    dataset: str = ""
    dataset_env: dict = field(default_factory=dict)  # `env` của dataset đang chọn: chỉ stack dùng chung instance mới có
    verbose: bool = False

    @property
    def compose(self):
        return Compose(self)

    @property
    def shared(self):
        return self.data.get("mode") == "shared"

    def group(self, name):
        return list(self.groups.get(name) or [])

    def groups_of(self, service):
        return [g for g, members in self.groups.items() if service in members]

    def active(self):
        """Service lên khi bật stack: không thuộc profile, hoặc profile đã được bật."""
        return [n for n, s in self.services.items() if not s["profiles"] or set(s["profiles"]) & set(self.profiles)]

    def before_gate(self):
        """Service bật trước cổng: mọi service đang bật, trừ nhóm `app` và `worker`."""
        late = set(self.group("app") + self.group("worker"))
        return [n for n in self.active() if n not in late]

    def test_dataset(self):
        for name, spec in self.data.get("datasets", {}).items():
            if spec["test"]:
                return name
        return ""


def find_manifests():
    """Stack đã khai báo: thư mục con của repo có `e2e-stack.yml`, và `tools/stacks/*.yml`."""
    found = OrderedDict()
    for base in (REPO, TOOLS / "stacks"):
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            manifest = entry / MANIFEST if base == REPO else entry
            if manifest.is_file() and manifest.suffix in (".yml", ".yaml"):
                found[entry.name if base == REPO else entry.stem] = manifest
    return found


def resolve(target):
    """Tên hoặc đường dẫn của stack → file manifest. Thiếu thì dùng stack mặc định của repo."""
    if not target:
        target = DEFAULT_TARGET
    path = Path(target)
    if path.is_dir():
        for name in (MANIFEST, MANIFEST[:-1] + "aml"):
            if (path / name).is_file():
                return path / name
        raise ToolError("Thư mục `%s` chưa có %s. Tạo file đó theo hướng dẫn ở tools/README.md." % (target, MANIFEST), 2)
    if path.is_file():
        return path
    from_repo = REPO / target  # gọi từ thư mục khác gốc repo vẫn nhận thư mục của repo
    if not path.exists() and from_repo.is_dir():
        path = from_repo
        if not (path / MANIFEST).is_file():
            raise ToolError("Thư mục `%s` chưa có %s. Tạo file đó theo hướng dẫn ở tools/README.md." % (target, MANIFEST), 2)
        return path / MANIFEST
    for ext in (".yml", ".yaml"):
        if (TOOLS / "stacks" / (target + ext)).is_file():
            return TOOLS / "stacks" / (target + ext)
    known = ", ".join(find_manifests()) or "chưa có"
    raise ToolError(
        "Không tìm thấy stack `%s`: không phải thư mục chứa %s, cũng không có tools/stacks/%s.yml. Stack đã khai báo: %s"
        % (target, MANIFEST, target, known),
        2,
    )


def read_raw(path):
    """Đọc manifest bằng Docker Compose, giữ nguyên `$`. Trả dict dưới khoá `x-e2e`."""
    path = Path(path).resolve()
    rc, out, err = read_compose_file(path)
    if rc:
        raise ToolError("Không đọc được manifest %s:\n%s%s" % (path, tail(err, 8), yaml_hint(path, err)), 2)
    try:
        return json.loads(out).get(ROOT_KEY) or {}
    except ValueError:
        raise ToolError("Docker Compose trả kết quả không phải JSON cho manifest %s." % path, 2)


def yaml_hint(path, err):
    """Với lỗi cú pháp YAML: in dòng bị lỗi và mẹo sửa thường gặp."""
    if not any(text in err for text in ("mapping values", "expected key", "did not find expected")):
        return ""
    found = re.search(r"line (\d+)", err)
    shown = ""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        if found and int(found.group(1)) <= len(lines):
            shown = "\n  dòng %s: %s" % (found.group(1), lines[int(found.group(1)) - 1].strip())
    except (OSError, ValueError):
        pass
    return "%s\nMẹo: chuỗi có `: ` hay `#` thì đặt trong nháy; anchor viết liền (`&ten`), không có khoảng trắng." % shown


def normalize(raw, manifest, p):
    """Dict thô từ manifest → Stack (chưa có model compose). Lỗi gom vào `p`."""
    at = manifest.name
    if not isinstance(raw, dict):
        p.add(at, "thân file phải là một mapping dưới khoá `%s:`" % ROOT_KEY)
        raw = {}
    S.unknown(raw, S.TOP_KEYS, at, p)
    root = (manifest.parent / str(raw.get("dir") or ".")).resolve()
    stack = Stack(name=str(raw.get("name") or root.name), dir=root, manifest=manifest)
    stack.description = _text(raw.get("description"), "description", p)
    stack.accounts = raw.get("accounts")

    compose = S.mapping(raw.get("compose"), "compose", p)
    S.unknown(compose, ("files", "project", "profiles", "env_files", "build_on_up"), "compose", p)
    files = compose.get("files") or []
    for name in files if isinstance(files, list) else []:
        if not (root / str(name)).is_file():
            p.add("compose.files", "không có file `%s` trong thư mục stack" % name)
    if isinstance(files, list) and files:
        stack.files = [root / str(name) for name in files]
    else:
        stack.files = default_compose_files(root)
        if not stack.files:
            p.add("compose.files", "thư mục stack không có compose file; khai báo đường dẫn ở đây")
    stack.project = _text(compose.get("project"), "compose.project", p)
    stack.profiles = S.names(compose.get("profiles", []), "compose.profiles", p)
    if "env_files" in compose:
        for name in S.names(compose["env_files"], "compose.env_files", p):
            if (root / name).is_file():
                stack.env_files.append(root / name)
            else:
                p.add("compose.env_files", "không có file `%s`" % name)
    elif (root / ".env").is_file():
        stack.env_files.append(root / ".env")
    stack.build_on_up = compose.get("build_on_up", False) is True
    if "build_on_up" in compose and not isinstance(compose["build_on_up"], bool):
        p.add("compose.build_on_up", "phải là true hoặc false")

    before = len(p.items)
    stack.data = S.data(raw.get("data"), "data", p)
    if not stack.data["reset"] and len(p.items) == before:
        p.add("data.reset", "không được rỗng: mỗi vòng bắt đầu bằng tạo lại dữ liệu test")

    groups = S.mapping(raw.get("groups"), "groups", p)
    for group, members in groups.items():
        stack.groups[str(group)] = S.names(members, "groups.%s" % group, p)
    owner = {}
    for group in S.LIFECYCLE:
        for member in stack.group(group):
            if member in owner:
                p.add("groups.%s" % group, "`%s` đã nằm trong nhóm `%s`" % (member, owner[member]))
            owner[member] = group

    apps = S.mapping(raw.get("apps"), "apps", p)
    for service, spec in apps.items():
        key = "apps.%s" % service
        spec = S.mapping(spec, key, p)
        S.unknown(spec, ("url", "health", "expect", "timeout"), key, p)
        if not isinstance(spec.get("url"), str) or not spec["url"]:
            p.add(key + ".url", "cần `url`: địa chỉ app trên máy host")
        stack.apps[str(service)] = {
            "url": spec.get("url") or "",
            "health": spec.get("health") or spec.get("url") or "",
            "expect": spec.get("expect", "200-399"),
            "timeout": S.number(spec["timeout"], key + ".timeout", p) if "timeout" in spec else None,
        }

    gate = S.mapping(raw.get("gate"), "gate", p)
    S.unknown(gate, ("services", "checks"), "gate", p)
    stack.gate_services = S.names(gate["services"], "gate.services", p) if "services" in gate else None
    stack.checks = S.checks(gate.get("checks"), "gate.checks", p)

    variants = S.mapping(raw.get("variants"), "variants", p)
    for name, spec in variants.items():
        key = "variants.%s" % name
        spec = S.mapping(spec, key, p)
        S.unknown(spec, ("description", "env"), key, p)
        env = S.mapping(spec.get("env"), key + ".env", p)
        if not env:
            p.add(key + ".env", "cần ít nhất một biến của stack để nhận diện variant")
        if any(not isinstance(v, (str, int)) or isinstance(v, bool) for v in env.values()):
            p.add(key + ".env", "giá trị phải là chuỗi hoặc số")
        stack.variants[str(name)] = {
            "description": str(spec.get("description") or ""),
            "env": {str(k): str(v) for k, v in env.items()},
        }

    commands = S.mapping(raw.get("commands"), "commands", p)
    for name, spec in commands.items():
        key = "commands.%s" % name
        spec = S.mapping(spec, key, p)
        S.unknown(spec, ("description", "steps"), key, p)
        if name in S.BUILTIN_COMMANDS:
            p.add(key, "trùng tên lệnh có sẵn của tools/stack")
        stack.commands[str(name)] = {
            "description": str(spec.get("description") or ""),
            "steps": S.steps(spec.get("steps"), key + ".steps", p, required=True),
        }

    hooks = S.mapping(raw.get("hooks"), "hooks", p)
    for name, spec in hooks.items():
        key = "hooks.%s" % name
        if name not in S.HOOKS:
            p.add(key, "chỉ có hook cho: %s" % ", ".join(S.HOOKS))
        spec = S.mapping(spec, key, p)
        S.unknown(spec, ("before", "after"), key, p)
        stack.hooks[str(name)] = {phase: S.steps(spec.get(phase), "%s.%s" % (key, phase), p) for phase in ("before", "after")}

    observe = raw.get("observe") or []
    if not isinstance(observe, list):
        p.add("observe", "phải là list")
        observe = []
    for i, entry in enumerate(observe):
        key = "observe[%d]" % i
        entry = S.mapping(entry, key, p)
        S.unknown(entry, ("name", "note", "url", "service", "var", "sql", "shell", "command"), key, p)
        if not entry.get("name"):
            p.add(key + ".name", "cần `name`")
        if "url" in entry:
            point = dict(entry, kind="url")
        else:
            point = S.probe({k: v for k, v in entry.items() if k not in ("name", "note")}, key, p)
            if point is None:
                continue
            point.update(name=entry.get("name"), note=entry.get("note"))
        stack.observe.append(point)

    db = S.mapping(raw.get("db"), "db", p)
    if db:
        S.unknown(db, ("service", "shell", "command"), "db", p)
        S.command_args(db, "db", p)
        if not isinstance(db.get("service"), str):
            p.add("db.service", "cần tên service")
        stack.db = dict(db)
    probes = S.all_probes(stack)
    needs_db = any(c["kind"] == "sql" for c in S.every_check(stack)) or any(o["kind"] == "sql" for _, o in probes)
    if needs_db and not stack.db:
        p.add("db", "cần khai báo: cách chạy một câu SQL trong stack (service và lệnh)")
    return stack


def default_compose_files(root):
    """Compose file dùng khi manifest không khai báo: file gốc, rồi file override cùng tiền tố nếu có.
    Truyền tường minh cho `docker compose` để biến `COMPOSE_FILE` của shell không len vào."""
    for name in COMPOSE_DEFAULTS:
        if (root / name).is_file():
            stem = name.rsplit(".", 1)[0]
            for ext in (".yaml", ".yml"):
                if (root / (stem + ".override" + ext)).is_file():
                    return [root / name, root / (stem + ".override" + ext)]
            return [root / name]
    return []


def _text(value, where, p):
    if value is None:
        return ""
    if not isinstance(value, str):
        p.add(where, "phải là chuỗi")
        return ""
    return value


def by_dependency(services):
    """Tên service xếp theo phụ thuộc (db trước api trước web); cùng tầng thì theo tên."""
    deps = {str(name): {str(d) for d in (spec.get("depends_on") or {})} for name, spec in services.items()}
    order, done = [], set()
    while len(order) < len(deps):
        ready = sorted(name for name, need in deps.items() if name not in done and need <= done)
        if not ready:
            order += sorted(name for name in deps if name not in done)
            break
        order += ready
        done |= set(ready)
    return order


def attach(stack, model, p):
    """Gắn model compose (service, volume) vào stack và kiểm mọi tham chiếu tới service."""
    stack.project = stack.project or str(model.get("name") or stack.name)
    services = model.get("services") or {}
    for name in by_dependency(services):
        spec = services[name]
        ports = [(int(str(x["target"]).split("/")[0]), str(x.get("published") or "")) for x in spec.get("ports") or [] if "target" in x]
        stack.services[str(name)] = {
            "profiles": [str(x) for x in spec.get("profiles") or []],
            "healthcheck": bool(spec.get("healthcheck")),
            "build": bool(spec.get("build")),
            "image": str(spec.get("image") or ""),
            "env": {str(k): v for k, v in (spec.get("environment") or {}).items()},  # đã nội suy theo env hiện tại của stack
            "ports": ports,
            "volumes": [str(v["source"]) for v in spec.get("volumes") or [] if v.get("type") == "volume"],
        }
    stack.volumes = OrderedDict((str(k), str((v or {}).get("name") or k)) for k, v in (model.get("volumes") or {}).items())

    def need(name, where):
        if name not in stack.services:
            p.add(where, "compose không có service `%s` (có: %s)" % (name, ", ".join(stack.services) or "không có"))

    def need_all(names, where):
        for name in names:
            need(name, where)

    for group, members in stack.groups.items():
        need_all(members, "groups.%s" % group)
    for service in stack.apps:
        need(service, "apps.%s" % service)
    for name in stack.gate_services or []:
        if name not in stack.groups:
            need(name, "gate.services")
    for name in stack.data["volumes"]:
        if name not in stack.volumes:
            p.add("data.volumes", "compose không khai báo volume `%s` (có: %s)" % (name, ", ".join(stack.volumes) or "không có"))
    for where, step in S.all_steps(stack):
        if step["kind"] in ("exec", "run"):
            need(step[step["kind"]], where)
        elif step["kind"] in ("start", "stop"):
            for name in step[step["kind"]]:
                if name not in stack.groups:
                    need(name, where)
        elif step["kind"] == "volume":
            for name in step["volume"]:
                if name != "*" and name not in stack.volumes:
                    p.add(where, "compose không khai báo volume `%s` (có: %s)" % (name, ", ".join(stack.volumes) or "không có"))
    for c in S.every_check(stack):
        if c["kind"] == "sql":
            if stack.db:
                need(stack.db["service"], "check `%s`" % c["name"])
        elif "service" in c:
            need(c["service"], "check `%s`" % c["name"])
    for where, probe in S.all_probes(stack):
        if probe["kind"] == "sql":
            if stack.db:
                need(stack.db["service"], where)
        elif "service" in probe:
            need(probe["service"], where)
    if stack.db:
        need(stack.db["service"], "db.service")
    return stack


def compose_config(stack):
    """Model compose đã nội suy biến, gồm cả service thuộc profile chưa bật."""
    rc, out, err = stack.compose.call(["--profile", "*", "config", "--format", "json"], check=False)
    if rc:
        raise ToolError("Compose file của stack không hợp lệ:\n%s" % tail(err, 15), 2)
    return json.loads(out)


def load(target=None, verbose=False):
    """Nạp stack: manifest → model compose → state → kiểm tham chiếu."""
    path = resolve(target).resolve()
    problems = S.Problems()
    stack = normalize(read_raw(path), path, problems)
    stack.verbose = verbose
    model = compose_config(stack)
    stack.project = stack.project or str(model.get("name") or stack.name)
    stack.dataset = state.load(stack.project)
    stack.dataset_env = dict((stack.data["datasets"].get(stack.dataset) or {}).get("env") or {})
    if stack.dataset_env:
        model = compose_config(stack)
    attach(stack, model, problems)
    problems.raise_if_any(path)
    return stack
