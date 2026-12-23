"""Kiểm thử không cần Docker daemon: manifest, schema, phép so sánh, placeholder, state, báo cáo HTML."""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest
from html.parser import HTMLParser
from unittest import mock
from urllib.parse import quote, unquote

TOOLS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))

from e2e_stack import checks, cli, manifest, netutil, report, report_html, state  # noqa: E402
from e2e_stack import schema as S  # noqa: E402
from e2e_stack.ui import ToolError  # noqa: E402

FAKE = types.SimpleNamespace(services={"db": {}, "api": {}, "mailpit": {}})


def step(value):
    p = S.Problems()
    return S.step(value, "x", p), p.items


def check(value):
    p = S.Problems()
    return S.check(value, "x", p), p.items


def data(value):
    p = S.Problems()
    return S.data(value, "data", p), p.items


class TestCli(unittest.TestCase):
    def test_every_command_has_parser_and_handler(self):
        self.assertEqual(sorted(cli.COMMANDS), sorted(cli.parsers()))
        self.assertEqual(sorted(cli.COMMANDS), sorted(cli.HANDLERS))
        self.assertEqual(sorted(S.BUILTIN_COMMANDS), sorted(list(cli.COMMANDS) + ["list"]))

    def test_exec_command_after_double_dash(self):
        opts = cli.parsers()["exec"].parse_args(["db", "--", "psql", "-At"])
        command = opts.command[1:] if opts.command[:1] == ["--"] else opts.command  # tuỳ phiên bản Python
        self.assertEqual((opts.service, command), ("db", ["psql", "-At"]))
        opts = cli.parsers()["exec"].parse_args(["db", "ls", "-la"])
        self.assertEqual(opts.command, ["ls", "-la"])

    def test_no_option_writes_variables(self):
        # Tools chỉ đọc biến của stack: không có lệnh `env`, và `up`, `start` không nhận cờ ghi biến.
        self.assertNotIn("env", cli.COMMANDS)
        for name in ("up", "start"):
            for flag in (["--env", "K=1"], ["-e", "K=1"], ["--unset", "K"], ["--variant", "a"], ["--default"]):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    cli.parsers()[name].parse_args(flag)

    def test_removed_env_command_explains_itself(self):
        for argv in (["env"], ["env", "--default"], ["sample", "env"]):
            with self.assertRaises(ToolError) as caught:
                cli.dispatch(argv)
            self.assertIn("Không còn lệnh `env`", caught.exception.message)


class TestStep(unittest.TestCase):
    def test_exec_shell(self):
        done, items = step({"name": "seed", "exec": "db", "shell": 'psql -U "$POSTGRES_USER"'})
        self.assertEqual((done["kind"], done["shell"]), ("exec", 'psql -U "$POSTGRES_USER"'))
        self.assertEqual(items, [])

    def test_two_kinds_rejected(self):
        _, items = step({"exec": "db", "host": "true"})
        self.assertTrue(any("đúng một khoá" in i for i in items))

    def test_typo_gets_suggestion(self):
        _, items = step({"exec": "db", "comand": ["true"]})
        self.assertTrue(any("`comand`" in i and "`command`" in i for i in items))

    def test_shell_and_command_together(self):
        _, items = step({"exec": "db", "shell": "true", "command": ["true"]})
        self.assertTrue(any("đúng một trong" in i for i in items))

    def test_volume_star_is_list(self):
        done, _ = step({"volume": "*"})
        self.assertEqual((done["kind"], done["volume"]), ("volume", ["*"]))

    def test_host_keeps_string(self):
        done, _ = step({"host": "echo $HOME"})
        self.assertEqual(done["host"], "echo $HOME")

    def test_list_of_steps_skips_broken(self):
        p = S.Problems()
        done = S.steps([{"stop": "app"}, {"nope": 1}, {"start": ["db"]}], "x", p)
        self.assertEqual([s["kind"] for s in done], ["stop", "start"])
        self.assertEqual(len(p.items), 1)


class TestCheck(unittest.TestCase):
    def test_var_takes_name_and_needs_comparator(self):
        done, items = check({"service": "api", "var": "SMTP_HOST", "equals": "mailpit"})
        self.assertEqual((done["kind"], done["name"]), ("env", "SMTP_HOST"))
        self.assertEqual(items, [])
        _, items = check({"service": "api", "var": "SMTP_HOST"})
        self.assertTrue(any("phép so sánh" in i for i in items))

    def test_note_has_no_comparator(self):
        _, items = check({"name": "ngoài", "note": "không gọi hệ thống ngoài", "equals": "1"})
        self.assertTrue(any("thông báo" in i for i in items))

    def test_two_comparators_rejected(self):
        _, items = check({"name": "x", "sql": "select 1", "equals": "1", "matches": "1"})
        self.assertTrue(any("đúng một phép so sánh" in i for i in items))

    def test_sql_check_needs_db_client(self):
        stack = manifest.Stack(name="s", dir=TOOLS, manifest=TOOLS / "e2e-stack.yml")
        stack.data = {"mode": "disposable", "source": "seed", "volumes": [], "reset": [], "verify": [], "current": None, "datasets": {}}
        stack.checks = [{"name": "x", "kind": "sql", "sql": "select 1", "equals": "1"}]
        p = S.Problems()
        manifest.normalize({"data": {"reset": [{"host": "true"}]}, "gate": {"checks": [{"name": "x", "sql": "select 1", "equals": "1"}]}}, stack.manifest, p)
        self.assertTrue(any(i.startswith("db:") for i in p.items))


class TestGateEnvLine(unittest.TestCase):
    """Dòng `env` của cổng: container đang chạy phải khớp env của stack ở biến định nghĩa variant hay dataset."""

    def setUp(self):
        self.stack = types.SimpleNamespace(
            name="demo",
            dataset="",
            dataset_env={},
            variants={"bugs-on": {"env": {"SAMPLE_BUGS": "on"}}},
            services={"api": {"env": {"SAMPLE_BUGS": "on"}}, "db": {"env": {}}},
        )
        self.containers = []
        patcher = mock.patch.object(checks.lifecycle, "containers", side_effect=lambda stack: self.containers)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def container(service, env, state="running"):
        return {"service": service, "state": state, "env": env}

    def test_matches_env_of_stack(self):
        self.containers = [self.container("api", {"SAMPLE_BUGS": "on"}), self.container("db", {"POSTGRES_USER": "u"})]
        done = checks.env_line(self.stack)
        self.assertEqual((done["ok"], done["detail"]), (True, "SAMPLE_BUGS=on"))

    def test_container_left_behind_after_env_change_fails(self):
        self.containers = [self.container("api", {"SAMPLE_BUGS": "off"})]
        done = checks.env_line(self.stack)
        self.assertEqual((done["ok"], done["blocking"]), (False, True))
        self.assertIn("SAMPLE_BUGS=on", done["detail"])  # env của stack
        self.assertIn("api: SAMPLE_BUGS=off", done["detail"])  # container đang chạy
        self.assertIn("tạo lại container", done["hint"])

    def test_only_running_services_that_receive_the_variable_are_checked(self):
        self.containers = [self.container("api", {"SAMPLE_BUGS": "off"}, state="exited"), self.container("db", {"SAMPLE_BUGS": "off"})]
        self.assertTrue(checks.env_line(self.stack)["ok"])
        self.containers = [self.container("api", {})]
        self.assertIn("api: chưa có SAMPLE_BUGS", checks.env_line(self.stack)["detail"])

    def test_dataset_variables_are_checked_the_same_way(self):
        self.stack.variants, self.stack.dataset, self.stack.dataset_env = {}, "e2e", {"APP_DB": "e2edb"}
        self.stack.services = {"api": {"env": {"APP_DB": "e2edb"}}}
        self.assertEqual(checks.env_line(self.stack)["detail"], "APP_DB=e2edb")
        self.containers = [self.container("api", {"APP_DB": "devdb"})]
        self.assertFalse(checks.env_line(self.stack)["ok"])

    def test_nothing_to_compare(self):
        self.stack.variants, self.containers = {}, []
        self.assertIsNone(checks.env_line(self.stack))  # không có variant, dataset không có env
        self.stack.variants = {"port-only": {"env": {"WEB_PORT": "5180"}}}
        self.assertIsNone(checks.env_line(self.stack))  # biến chỉ dùng để nội suy: không đi vào container nào


class TestData(unittest.TestCase):
    def test_reset_is_required(self):
        _, items = data({"mode": "disposable"})
        self.assertTrue(any(i.startswith("data.reset") for i in items))

    def test_shared_needs_current_and_test_dataset(self):
        value = {"mode": "shared", "reset": [{"host": "true"}], "datasets": {"dev": {"equals": "dev"}}}
        _, items = data(value)
        self.assertTrue(any(i.startswith("data.current") for i in items))
        self.assertTrue(any("test: true" in i for i in items))
        value["datasets"]["e2e"] = {"test": True, "equals": "e2e"}
        _, items = data(value)
        self.assertFalse(any("test: true" in i for i in items))

    def test_shared_rejects_volume_steps_and_volumes(self):
        value = {
            "mode": "shared",
            "volumes": ["db-data"],
            "reset": [{"volume": "*"}, {"host": "true"}],
            "current": {"service": "api", "var": "DB"},
            "datasets": {"e2e": {"test": True, "equals": "e2e"}},
        }
        _, items = data(value)
        self.assertTrue(any("dữ liệu dev" in i and "reset[0]" in i for i in items))
        self.assertTrue(any(i.startswith("data.volumes") for i in items))

    def test_disposable_rejects_dataset_keys(self):
        _, items = data({"reset": [{"host": "true"}], "datasets": {"e2e": {"test": True, "equals": "x"}}})
        self.assertTrue(any("mode: shared" in i for i in items))


class TestNormalize(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / ".env").write_text("A=1\n", encoding="utf-8")
            (base / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            p = S.Problems()
            raw = {
                "data": {"reset": [{"exec": "db", "shell": "true"}]},
                "groups": {"infra": ["db"], "app": "web"},
                "apps": {"web": {"url": "http://localhost:{port}"}},
                "gate": {"checks": [{"name": "n", "note": "x"}]},
            }
            stack = manifest.normalize(raw, base / "e2e-stack.yml", p)
            self.assertEqual(p.items, [])
            self.assertEqual(stack.name, base.name)
            self.assertEqual(stack.env_files, [stack.dir / ".env"])
            self.assertEqual(stack.files, [stack.dir / "docker-compose.yml"])
            self.assertEqual(dict(stack.groups), {"infra": ["db"], "app": ["web"]})
            self.assertEqual(stack.apps["web"], {"url": "http://localhost:{port}", "health": "http://localhost:{port}", "expect": "200-399", "timeout": None})
            self.assertIsNone(stack.gate_services)
            self.assertEqual(stack.checks[0]["kind"], "note")

    def test_default_compose_files_follow_compose_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            self.assertEqual(manifest.default_compose_files(base), [])
            (base / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            (base / "docker-compose.override.yml").write_text("services: {}\n", encoding="utf-8")
            self.assertEqual([f.name for f in manifest.default_compose_files(base)], ["docker-compose.yml", "docker-compose.override.yml"])
            (base / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
            self.assertEqual([f.name for f in manifest.default_compose_files(base)], ["compose.yaml"])

    def test_service_in_two_lifecycle_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
            p = S.Problems()
            raw = {"data": {"reset": [{"host": "true"}]}, "groups": {"infra": ["api"], "app": ["api"]}}
            manifest.normalize(raw, base / "e2e-stack.yml", p)
            self.assertTrue(any("đã nằm trong nhóm" in i for i in p.items))

    def test_command_cannot_shadow_builtin(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
            p = S.Problems()
            raw = {"data": {"reset": [{"host": "true"}]}, "commands": {"gate": {"steps": [{"host": "true"}]}}}
            manifest.normalize(raw, base / "e2e-stack.yml", p)
            self.assertTrue(any("trùng tên" in i for i in p.items))


class TestAttach(unittest.TestCase):
    MODEL = {
        "name": "proj",
        "services": {
            "web": {"depends_on": {"api": {}}, "ports": [{"target": 80, "published": "5180"}]},
            "api": {"depends_on": {"db": {"condition": "service_healthy"}}, "build": {"context": "."}},
            "db": {"volumes": [{"type": "volume", "source": "db-data", "target": "/data"}]},
            "tool": {"profiles": ["tools"]},
        },
        "volumes": {"db-data": {"name": "proj_db-data"}},
    }

    def stack(self, raw, p):
        return manifest.attach(manifest.normalize(raw, pathlib.Path("/tmp/e2e-stack.yml"), p), self.MODEL, p)

    def test_order_and_profiles(self):
        p = S.Problems()
        stack = self.stack({"data": {"reset": [{"host": "true"}]}}, p)
        self.assertEqual(list(stack.services), ["db", "tool", "api", "web"])
        self.assertEqual(stack.active(), ["db", "api", "web"])
        self.assertEqual(stack.volumes, {"db-data": "proj_db-data"})
        self.assertTrue(stack.services["api"]["build"])

    def test_unknown_references(self):
        p = S.Problems()
        raw = {
            "data": {"volumes": ["nope"], "reset": [{"exec": "ghost", "shell": "true"}]},
            "groups": {"infra": ["db2"]},
            "gate": {"services": ["infra", "nope"]},
        }
        self.stack(raw, p)
        joined = "\n".join(p.items)
        self.assertIn("volume `nope`", joined)
        self.assertIn("service `ghost`", joined)
        self.assertIn("`db2`", joined)
        self.assertIn("gate.services", joined)
        self.assertEqual(sum(1 for i in p.items if i.startswith("gate.services: compose không có service `nope`")), 1)

    def test_cycle_does_not_hang(self):
        model = {"services": {"a": {"depends_on": {"b": {}}}, "b": {"depends_on": {"a": {}}}}}
        self.assertEqual(manifest.by_dependency(model["services"]), ["a", "b"])


class TestNetutil(unittest.TestCase):
    def test_status_matches(self):
        yes = [("200-399", 302), ("200", 200), ("200, 301", 301), ("2xx", 204), ("any", 503), ("", 500), (["200", "404"], 404), ("!200", 500)]
        no = [("200-399", 500), ("200", 204), ("3xx", 200), ("!200", 200)]
        for expect, status in yes:
            self.assertTrue(netutil.status_matches(expect, status), (expect, status))
        for expect, status in no:
            self.assertFalse(netutil.status_matches(expect, status), (expect, status))

    def test_json_get(self):
        self.assertEqual(netutil.json_get({"a": {"b": [{"c": 1}]}}, "a.b.0.c"), 1)
        self.assertIs(netutil.json_get({"a": 1}, "b"), netutil.MISSING)
        self.assertIs(netutil.json_get([1], "0"), 1)

    def test_env_value_precedence(self):
        """Biến của dataset > shell > env file: không còn lớp state nào đứng trên shell."""
        names = ["E2E_UNIT_%s" % k for k in "ABC"]
        with tempfile.TemporaryDirectory() as tmp:
            env_file = pathlib.Path(tmp) / ".env"
            env_file.write_text("".join("%s=file\n" % n for n in names), encoding="utf-8")
            stack = types.SimpleNamespace(env_files=[env_file], dataset_env={names[2]: "dataset"})
            with mock.patch.dict(os.environ, {names[1]: "shell", names[2]: "shell"}):
                self.assertEqual([netutil.env_value(stack, n) for n in names], ["file", "shell", "dataset"])

    def test_resolve_placeholders(self):
        stack = types.SimpleNamespace(
            project="p",
            dataset_env={"FROM_DATASET": "d"},
            env_files=[],
            services={"web": {"ports": [(80, 5180), (9000, "")]}, "db": {"ports": [(5432, 55432)]}},
        )
        saved = netutil.project_containers
        netutil.project_containers = lambda project: [
            {"service": "web", "state": "running", "ports": [(80, 6199)]},
            {"service": "db", "state": "exited", "ports": [(5432, 1)]},
        ]
        try:
            self.assertEqual(netutil.resolve(stack, "http://localhost:{port}", "web"), "http://localhost:6199")
            self.assertEqual(netutil.resolve(stack, "http://localhost:{web.port}/api"), "http://localhost:6199/api")
            self.assertEqual(netutil.resolve(stack, "postgres://localhost:{db.port}/x"), "postgres://localhost:55432/x")
            self.assertEqual(netutil.resolve(stack, "{env:FROM_DATASET}|{env:UNSET_XX:-dft}"), "d|dft")
            self.assertEqual(netutil.resolve(stack, "{env:E2E_STACK_NOPE_XYZ}"), "")
            with self.assertRaises(ToolError):
                netutil.resolve(stack, "http://localhost:{port:9000}", "web")
        finally:
            netutil.project_containers = saved
        self.assertTrue(netutil.has_placeholder("a {port} b"))


class TestJudge(unittest.TestCase):
    def judge(self, value, **check):
        check.setdefault("kind", "sql")
        check.setdefault("name", "x")
        return checks.judge(value, check, FAKE)

    def test_comparators(self):
        self.assertEqual(self.judge("2", equals=2)[0], True)
        self.assertEqual(self.judge("2.0", equals="2")[0], True)
        self.assertEqual(self.judge("x", not_equals="x")[0], False)
        self.assertEqual(self.judge("mailpit", contains="pit")[0], True)
        self.assertEqual(self.judge("a b", not_contains="c")[0], True)
        self.assertEqual(self.judge("e2e-db", matches=r"e2e")[0], True)
        self.assertEqual(self.judge("dev-db", not_matches=r"e2e")[0], True)
        self.assertEqual(self.judge("", empty=True)[0], True)
        self.assertEqual(self.judge(None, empty=True)[0], True)
        self.assertEqual(self.judge("x", empty=True)[0], False)

    def test_fail_detail_mentions_actual_and_expected(self):
        passed, detail, _ = self.judge("dev", equals="e2e")
        self.assertEqual((passed, detail), (False, "thực tế dev, mong e2e"))
        self.assertEqual(self.judge("x", not_equals="x")[1], "thực tế x, mong không x")

    def test_local(self):
        for value in ("", "smtp://mailpit:1025", "http://127.0.0.1:9000/x", "mailpit:1025", "db", "https://user:pw@api@localhost:8443/x"):
            self.assertTrue(self.judge(value, local=True)[0], value)
        for value in ("smtp.gmail.com", "https://api.vendor.com/v1", "vendor"):
            self.assertFalse(self.judge(value, local=True)[0], value)

    def test_secret_is_masked(self):
        _, detail, shown = self.judge("abc", kind="env", var="BOT_TOKEN", equals="abc")
        self.assertEqual((detail, shown), ("= <đã đặt>", "<đã đặt>"))

    def test_http(self):
        self.assertEqual(checks.judge((503, b"nope"), {"kind": "http", "name": "h", "expect": "200"}, FAKE)[0], False)
        self.assertEqual(checks.judge((200, b'{"status":"ok"}'), {"kind": "http", "name": "h", "json": {"status": "ok"}}, FAKE)[0], True)
        passed, detail, _ = checks.judge((200, b'{"status":"down"}'), {"kind": "http", "name": "h", "json": {"status": "ok"}}, FAKE)
        self.assertEqual((passed, detail), (False, "HTTP 200, `status` thực tế 'down', mong 'ok'"))
        self.assertEqual(checks.judge((200, b"<html>"), {"kind": "http", "name": "h", "json": {"a": 1}}, FAKE)[0], False)

    def test_note_host_exec(self):
        self.assertEqual(checks.judge("chỉ để biết", {"kind": "note", "name": "n"}, FAKE), (True, "chỉ để biết", None))
        self.assertEqual(checks.judge((1, "", "boom"), {"kind": "host", "name": "h"}, FAKE)[:2], (False, "exit 1 · boom"))
        self.assertEqual(checks.judge("", {"kind": "exec", "name": "e"}, FAKE)[:2], (True, "exit 0"))


class TestState(unittest.TestCase):
    def test_parse_pairs(self):
        self.assertEqual(state.parse_pairs(["A=1", "B="]), {"A": "1", "B": ""})
        for bad in (["A"], ["E2E_DATA=x"], ["A=1\n2"]):
            with self.assertRaises(ToolError):
                state.parse_pairs(bad)

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"E2E_STACK_STATE_DIR": tmp}):
            state.save("proj", "e2e")
            self.assertEqual(state.load("proj"), "e2e")
            state.save("proj")
            self.assertEqual(state.load("proj"), "")

    def test_variable_lines_of_old_state_are_ignored(self):
        # Phiên bản cũ ghi cả biến ghi đè vào state. Giờ state chỉ còn dataset: biến chỉ đọc từ env của stack.
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"E2E_STACK_STATE_DIR": tmp}):
            state.path("proj").write_text("# State của tools/stack.\nSAMPLE_BUGS=off\nE2E_DATA=e2e\n", encoding="utf-8")
            self.assertEqual(state.load("proj"), "e2e")
            state.save("proj", "e2e")
            self.assertNotIn("SAMPLE_BUGS", state.path("proj").read_text(encoding="utf-8"))


class _Balance(HTMLParser):
    """Thẻ mở và thẻ đóng của HTML dựng ra phải khớp; thẻ rỗng bỏ qua."""

    VOID = {"area", "base", "br", "circle", "col", "embed", "hr", "img", "input", "link", "meta", "path", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:  # thẻ tự đóng <path/> báo cả đóng: bỏ qua
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append("</%s> khi đang mở %s" % (tag, self.stack[-1:] or "không có thẻ nào"))
        else:
            self.stack.pop()


def _unbalanced(page):
    checker = _Balance()
    checker.feed(page)
    return checker.errors + ["chưa đóng: %s" % tag for tag in checker.stack]


def _card(page, order):
    """Thẻ mở của thẻ card kịch bản thứ `order`."""
    at = page.index('id="s%d"' % order)
    return page[page.rfind("<details", 0, at) : page.index(">", at)]


def _has(text, *wanted):
    missing = [t for t in wanted if t not in text]
    if missing:
        raise AssertionError("thiếu trong văn bản: %r" % missing)


def _has_not(text, *unwanted):
    left = [t for t in unwanted if t in text]
    if left:
        raise AssertionError("vẫn còn trong văn bản: %r" % left)


def _write_json(path, data):
    pathlib.Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _pw_spec(title, project="web", status="expected", file="a.spec.ts", line=10, description="", error="", steps=("Mở trang",), attachments=()):
    """Một spec kiểu Playwright trong file JSON của runner."""
    state = {"expected": "passed", "unexpected": "failed", "flaky": "passed", "skipped": "skipped"}[status]
    result = {
        "status": state,
        "duration": 1400 if status == "unexpected" else 350,
        "steps": [{"title": step, "duration": 100, "category": "test.step"} for step in steps],
        "attachments": list(attachments),
        "error": {"message": error if status == "unexpected" else ""},
    }
    results = [] if status == "skipped" else [result] if status != "flaky" else [dict(result, status="failed", duration=900), result]
    return {
        "title": title,
        "ok": status == "expected",
        "file": file,
        "line": line,
        "annotations": [{"type": "description", "description": description}] if description else [],
        "tests": [{"projectName": project, "status": status, "expectedStatus": "passed", "annotations": [], "results": results}],
    }


def _pw_file(specs, start="2026-12-22T17:36:37.910Z"):
    return {"stats": {"startTime": start, "duration": 3800}, "suites": [{"title": "Nhóm @auth", "file": "a.spec.ts", "specs": specs, "suites": []}]}


def _spec(parts=("run-1.json", "run-2.json")):
    runs = []
    for i, name in enumerate(parts):
        runs.append({"label": "Lần %d" % (i + 1), "parts": [{"label": name[:-5], "file": name, "scenarios": "web", "command": "npm test"}]})
    return {"scope": "toàn bộ 3 case", "gate": {"passed": True}, "data": {"source": "seed", "recreated": True}, "badges": {"@auth": "Đăng nhập", "@web": "Giao diện web"}, "runs": runs}


def _round(root, spec, files, name="round-0031", day="23"):
    """Stack `demo` ở `root`, vòng `name` của ngày `day` với round.json và các file kết quả."""
    rnd = root / "demo" / "e2e-results" / "2026-12" / day / name
    rnd.mkdir(parents=True, exist_ok=True)
    _write_json(rnd / "round.json", spec)
    for fname, data in files.items():
        _write_json(rnd / fname, data)
    stack = types.SimpleNamespace(name="demo", dir=root / "demo", description="App demo")
    return stack, rnd


def _ids(model):
    return [(sc["id"], sc["status"]) for group in model["groups"] for sc in group["cases"]]


class TestReport(unittest.TestCase):
    def test_outcome_follows_the_twice_rule(self):
        table = {
            ("pass", "pass"): "full", ("pass", "fail"): "partial", ("pass", "flake"): "partial", ("fail", "fail"): "failed",
            ("flake", "flake"): "failed", ("pass", "skip"): "notrun", ("pass", "none"): "notrun", ("blocked", "blocked"): "notrun",
            ("skip",): "notrun", ("pass",): "full", (): "notrun",
        }  # noqa: E501
        for states, want in table.items():
            self.assertEqual(report.outcome(list(states)), want, states)

    def test_round_from_playwright_json(self):
        specs = [
            _pw_spec("TC-A-001: Việc A @auth @web", description="Case chứng minh A"),
            _pw_spec("TC-A-002: Việc B @auth", line=20, steps=("Mở trang", "Bấm lưu", "Tải lại")),
            _pw_spec("Cổng của stack đạt", project="gate"),
            _pw_spec("Đăng nhập người dùng seed", project="setup-anh"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stack, rnd = _round(root, _spec(), {"run-1.json": _pw_file(specs), "run-2.json": _pw_file(specs, "2026-12-22T17:37:28.040Z")})
            model = report.build(stack, rnd)
            page = report_html.render(model)
        self.assertEqual(model["verdict"], "pass")
        self.assertEqual((model["total"], model["counts"]), (2, {"full": 2, "partial": 0, "failed": 0, "notrun": 0}))
        self.assertEqual(model["stats"], {"attempts": 4, "passed": 4, "flaky": 0, "blocked": 0, "skipped": 0, "setup": 2})
        self.assertEqual([(s["id"], s["title"], s["tags"]) for s in model["groups"][0]["cases"]], [("TC-A-001", "Việc A", ["@auth", "@web"]), ("TC-A-002", "Việc B", ["@auth"])])
        second = model["groups"][0]["cases"][1]
        self.assertEqual([step["title"] for step in second["runs"]["Lần 1"]["steps"]], ["Mở trang", "Bấm lưu", "Tải lại"])
        self.assertEqual(model["groups"][0]["cases"][0]["description"], "Case chứng minh A")
        self.assertEqual((model["groups"][0]["key"], model["groups"][0]["title"]), ("a", "Nhóm"))
        self.assertEqual((model["unknown_tags"], [step["name"] for step in model["pipeline"]]), ([], ["Cổng", "Lần 1", "Lần 2"]))
        self.assertEqual((model["round"]["started"].hour, model["round"]["started"].minute), (0, 31))  # đọc từ tên thư mục
        self.assertAlmostEqual((model["runs"][0]["end"] - model["runs"][0]["start"]).total_seconds(), 3.8)
        self.assertEqual(_unbalanced(page), [])
        _has(page, "Báo cáo E2E — demo", "2/2 kịch bản đạt cả 2 lần", "Đạt 2/2 lần", "2 trên 2 kịch bản đạt cả 2 lần · tách riêng 2 bước chuẩn bị", "Case chứng minh A", "Bấm lưu", "Đăng nhập người dùng seed")
        self.assertNotIn(" open", _card(page, 0))  # kịch bản đạt mặc định thu gọn
        _has(page, 'title="Đăng nhập">@auth</span>')  # badge tự giải nghĩa

    def test_failed_partial_and_not_run(self):
        run1 = [_pw_spec("TC-A-00%d: Việc %d" % (i, i), status="unexpected", error="boom") if i == 5 else _pw_spec("TC-A-00%d: Việc %d" % (i, i)) for i in range(1, 6)]
        run2 = [_pw_spec("TC-A-001: Việc 1", status="flaky"), _pw_spec("TC-A-002: Việc 2", status="unexpected", error="Locator.toBeVisible: Timeout 5000ms"), _pw_spec("TC-A-004: Việc 4"), _pw_spec("TC-A-005: Việc 5", status="unexpected", error="boom")]
        spec = _spec()
        spec["not_run"] = [{"id": "TC-A-003", "title": "Việc 3", "run": "Lần 2", "status": "skipped", "reason": "người dùng yêu cầu bỏ qua ở lần này"}]
        spec["analysis"] = {"TC-A-002": {"stopped_at": "bước 3", "expected": "thấy nút Lưu", "actual": "không thấy", "kind": "lỗi sản phẩm", "preexisting": False}, "TC-A-005": {"kind": "test case", "preexisting": True}}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stack, rnd = _round(root, spec, {"run-1.json": _pw_file(run1), "run-2.json": _pw_file(run2)})
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = report.run(stack)
            page = (rnd / "report.html").read_text(encoding="utf-8")
            model = report.build(stack, rnd)
        self.assertEqual(code, 0)  # dựng được báo cáo là xong, bất kể vòng đạt hay không
        self.assertEqual(model["verdict"], "fail")
        self.assertEqual(_ids(model), [("TC-A-001", "partial"), ("TC-A-002", "partial"), ("TC-A-003", "notrun"), ("TC-A-004", "full"), ("TC-A-005", "failed")])
        self.assertEqual(model["counts"], {"full": 1, "partial": 2, "failed": 1, "notrun": 1})
        self.assertEqual((model["stats"]["flaky"], model["stats"]["skipped"], model["preexisting"]["flagged"]), (1, 1, 1))
        self.assertIn("vòng chưa đạt · 1/5 kịch bản đạt cả 2 lần", out.getvalue())
        self.assertIn("`TC-A-001` không đạt nhưng `analysis` chưa có gì", out.getvalue())
        _has(page, "1 chưa đạt, 2 chỉ đạt 1/2 lần, 1 không chạy đủ trên 5 kịch bản", "Đi thẳng đến kịch bản chưa đạt (3)", "Dừng ở bước", "thấy nút Lưu", "Locator.toBeVisible: Timeout 5000ms", "không ổn định", "1 lỗi có sẵn từ trước", "1 bỏ qua", "người dùng yêu cầu bỏ qua ở lần này")
        self.assertIn(" open", _card(page, 1))
        self.assertIn(" open", _card(page, 4))
        self.assertIn('data-status="notrun"', _card(page, 2))
        self.assertEqual(_unbalanced(page), [])

    def test_gate_blocks_the_round(self):
        gate = {"ok": False, "lines": [{"name": "data", "ok": True, "detail": "disposable", "hint": "", "blocking": True}, {"name": "queue", "ok": False, "detail": "2 jobs đang chờ", "hint": "Bật worker rồi chạy cổng lại", "blocking": True}]}
        spec = {"scope": "smoke", "gate": {"passed": False, "file": "gate.json"}, "data": {"source": "seed", "recreated": True}, "not_run": [{"id": "TC-A-001", "title": "A", "status": "blocked", "reason": "cổng chặn"}]}
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"gate.json": gate})
            model = report.build(stack, rnd)
        page = report_html.render(model)
        self.assertEqual((model["verdict"], model["gate"]["summary"], model["stats"]["blocked"]), ("blocked", "bị chặn ở: queue", 1))
        self.assertEqual(_ids(model), [("TC-A-001", "notrun")])
        self.assertEqual(model["groups"][0]["cases"][0]["states"], [])
        self.assertEqual([step["ok"] for step in model["pipeline"]], [False])
        _has(page, "Cổng chặn vòng này: không kịch bản nào được chạy", "Bật worker rồi chạy cổng lại", "cổng chặn", "1 bị chặn", "FAIL")
        self.assertEqual(_unbalanced(page), [])

    def test_manual_results_and_explicit_start(self):
        rows = [
            {"id": "TC-M-001", "title": "Mở trang", "suite": "auth", "suite_title": "Xác thực", "status": "pass", "steps": [{"title": "Mở /login", "ok": True, "duration_ms": 300}]},
            {"id": "TC-M-002", "title": "Đăng nhập sai", "status": "fail", "error": "vẫn vào được /tasks", "steps": [{"title": "Nhập sai mật khẩu", "ok": True}, {"title": "Bấm Đăng nhập", "ok": False, "error": "đã vào /tasks"}]},
        ]
        spec = {"scope": "hai case", "started": "2026-12-23 01:15", "gate": {"passed": True}, "data": {"source": "seed", "recreated": False}, "runs": [{"label": "Lần duy nhất", "parts": [{"file": "cases.json", "format": "manual"}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"cases.json": rows})
            model = report.build(stack, rnd)
            page = report_html.render(model)
            spec["started"] = "23/12/2026"
            _write_json(rnd / "round.json", spec)
            with self.assertRaises(ToolError) as caught:
                report.build(stack, rnd)
        self.assertIn("`started` phải có dạng", caught.exception.message)
        self.assertEqual((model["round"]["started"].hour, model["round"]["started"].minute), (1, 15))
        self.assertEqual(_ids(model), [("TC-M-001", "full"), ("TC-M-002", "failed")])
        self.assertEqual([(g["title"], len(g["cases"])) for g in model["groups"]], [("Xác thực", 1), ("kịch bản", 1)])
        self.assertEqual(_unbalanced(page), [])
        _has(page, "Bắt đầu lúc <b>01:15:00 23/12/2026</b>", "Xác thực", "Mở /login", "đã vào /tasks", "vẫn vào được /tasks", "Chưa đạt", "KHÔNG tạo lại: trái luật mỗi vòng một dữ liệu mới")

    def test_html_is_escaped_and_balanced(self):
        title = 'TC-X-001: <script>alert("x")</script> & <img src=x onerror=alert(1)> @web'
        spec = _spec(("run-1.json",))
        spec["notes"] = [{"title": "<b>Ghi chú</b>", "text": "Dòng một\ncùng đoạn.\n\n- gạch **đậm**\n- `code` <i>"}, {"title": "Tiêu đề", "text": '<a href="javascript:alert(1)">x</a>'}]
        spec["residue"] = ["<script>bad()</script> còn trong DB"]
        spec["stack_after"] = {"where": "ở dữ liệu test <b>", "return": "tools/stack down"}
        spec["dossier"] = [{"title": "Kiểm <code>", "rows": [["Nhãn <x>", "Giá trị `tools/stack status` <y>"]]}]
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"run-1.json": _pw_file([_pw_spec(title)])})
            page = report_html.render(report.build(stack, rnd))
        self.assertEqual(_unbalanced(page), [])
        body = page.split("<body>")[1]
        _has_not(body, "<script>alert", "<img src=x", "<i>", "<b>Ghi chú", "<script>bad()", '<a href="javascript', "<x>", "<y>")
        _has(body, "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", "<strong>đậm</strong>", "<code>code</code>", '<ul class="list"><li>gạch ', "Dòng một<br>cùng đoạn.</p>")

    def test_secrets_are_masked(self):
        call = "Call log:\n  - waiting for getByLabel('Mật khẩu')\n  - locator resolved to <input type=\"password\">\n  - fill(\"E2e-Fake-Pass-2026\")\n  - waiting for element to be visible\n  - retrying fill action\n  - retrying fill action\n  - retrying fill action\n  - fill(\"Anh Example\")"
        spec = _spec(("run-1.json",))
        spec["redact"] = ["S3cr3tValue"]
        spec["notes"] = [{"title": "Kết nối", "text": "postgres://user:p4ssw0rd@db:5432/x · password: E2e-Fake-Pass-2026 · cookie: sid=abcdefgh · Bearer abcdef1234567890 · mật khẩu riêng S3cr3tValue"}]
        spec["dossier"] = [{"title": "Biến", "rows": [["tok", "API_TOKEN=tok_1234567890"]]}]
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"run-1.json": _pw_file([_pw_spec("TC-A-001: A", status="unexpected", error=call)])})
            page = report_html.render(report.build(stack, rnd))
        body = page.split("<body>")[1]
        _has_not(body, "E2e-Fake-Pass-2026", "p4ssw0rd", "sid=abcdefgh", "tok_1234567890", "S3cr3tValue")
        _has(body, "postgres://user:••••@db:5432/x", "password: ••••", "cookie: ••••", "Bearer ••••", "mật khẩu riêng ••••", "API_TOKEN=••••", "fill(&quot;••••&quot;)", "fill(&quot;Anh Example&quot;)", "getByLabel(&#x27;Mật khẩu&#x27;)")

    def test_images_follow_the_embed_budget(self):
        spec = _spec()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            small, big = root / "small.png", root / "big.png"
            small.write_bytes(b"\x89PNG" + b"0" * 1000)
            big.write_bytes(b"\x89PNG" + b"0" * (400 * 1024 + 1))
            attachment = [{"name": "screenshot", "path": str(small), "contentType": "image/png"}, {"name": "screenshot", "path": str(big), "contentType": "image/png"}]
            failed = [_pw_spec("TC-A-001: A", status="unexpected", attachments=attachment)]
            stack, rnd = _round(root, spec, {"run-1.json": _pw_file(failed), "run-2.json": _pw_file(failed)})
            model = report.build(stack, rnd)
            kept = sorted(p.relative_to(rnd).as_posix() for p in rnd.rglob("*.png"))
            page = report_html.render(model)
            saved = report.IMAGE_BUDGET
            try:  # giới hạn số ảnh: một ảnh mỗi lần dựng
                report.IMAGE_BUDGET = (saved[0], 1, saved[2])
                limited = report.build(stack, rnd)
            finally:
                report.IMAGE_BUDGET = saved
        self.assertEqual(kept, ["evidence/TC-A-001/Lần_1/big.png", "evidence/TC-A-001/Lần_1/small.png", "evidence/TC-A-001/Lần_2/big.png", "evidence/TC-A-001/Lần_2/small.png"])
        self.assertEqual(sorted(rel for rel, data in model["embed"].items() if data), ["evidence/TC-A-001/Lần_1/small.png", "evidence/TC-A-001/Lần_2/small.png"])
        self.assertEqual([rel for rel, data in limited["embed"].items() if data], ["evidence/TC-A-001/Lần_1/small.png"])
        self.assertEqual(page.count("data:image/png;base64,"), 2)  # ảnh to hơn 400 KB chỉ có link
        self.assertIn('href="%s"' % quote("evidence/TC-A-001/Lần_1/big.png", safe="/"), page)

    def test_run_writes_report_and_latest_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stack, rnd = _round(root, _spec(), {"run-1.json": _pw_file([_pw_spec("TC-A-001: A")]), "run-2.json": _pw_file([_pw_spec("TC-A-001: A")])})
            (rnd / "gate.txt").write_text("OK   cổng          đạt 7/7 dòng\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(report.run(stack, str(rnd)), 0)
            latest = root / "demo" / "e2e-results" / "latest" / "report.html"
            self.assertTrue(latest.is_file() and (rnd / "report.html").is_file())
            self.assertIn("[e2e-html-report] kept: %s\n" % (rnd / "report.html"), out.getvalue())
            self.assertIn("vòng đạt · 1/1 kịch bản đạt", out.getvalue())
            self.assertIn(str(latest), out.getvalue())
            for base, prefix in ((rnd, ""), (latest.parent, "../2026-12/23/round-0031/")):
                page = (base / "report.html").read_text(encoding="utf-8")
                hrefs = [h for h in report_html.re.findall(r'href="([^"]+)"', page) if not h.startswith(("#", "data:"))]
                self.assertIn('href="%srun-1.json"' % prefix, page)
                self.assertIn('href="%sgate.txt"' % prefix, page)
                self.assertNotIn("report.html", "".join(hrefs))  # báo cáo không tự liệt kê chính nó
                for href in hrefs:
                    self.assertTrue((base / unquote(href)).exists(), "%s → %s" % (base, href))

    def test_find_round(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            spec, files = _spec(("run-1.json",)), {"run-1.json": _pw_file([_pw_spec("TC-A-001: A")])}
            stack, rnd = _round(root, spec, files)
            os.utime(rnd / "round.json", (1700000000, 1700000000))
            self.assertEqual(report.find_round(stack), str(rnd))  # vòng mới nhất có round.json
            for target in ("round-0031", "2026-12/23/round-0031", str(rnd)):
                self.assertEqual(report.find_round(stack, target), str(rnd))
            _, newer = _round(root, spec, files, name="round-0045")
            os.utime(newer / "round.json", (1700000100, 1700000100))
            self.assertEqual(report.find_round(stack), str(newer))
            _round(root, spec, files, name="round-0045", day="22")
            for target, message in (("round-9999", "Không thấy vòng `round-9999`"), ("round-0045", "Tên vòng `round-0045` không duy nhất")):
                with self.assertRaises(ToolError) as caught:
                    report.find_round(stack, target)
                self.assertEqual((caught.exception.code, caught.exception.message.startswith(message)), (2, True))

    def test_round_json_is_validated(self):
        files = {"run-1.json": _pw_file([_pw_spec("TC-A-001: A")]), "cases.json": [{"title": "A", "status": "maybe"}], "cases2.json": [{"title": "B", "evidence": ["mat.png"]}]}
        bad = [
            (lambda s: s.pop("scope"), "`round.json` thiếu `scope`"),
            (lambda s: s.pop("gate"), "`round.json` thiếu `gate`"),
            (lambda s: s["gate"].pop("passed"), "`gate` thiếu `passed`"),
            (lambda s: s["gate"].__setitem__("passed", "yes"), "`gate.passed` phải là true hoặc false"),
            (lambda s: s["data"].pop("recreated"), "`data` thiếu `recreated`"),
            (lambda s: s.pop("runs"), "`runs` rỗng trong khi cổng đạt"),
            (lambda s: s["runs"].append(dict(s["runs"][0])), "Nhãn `Lần 1` dùng cho hai lần chạy ở runs[1]"),
            (lambda s: s["runs"][0]["parts"].append({"file": "run-1.json", "format": "cucumber"}), "Không biết format `cucumber`"),
            (lambda s: s["runs"][0]["parts"].append({"file": "missing.json"}), "Không đọc được"),
            (lambda s: s["runs"][0]["parts"].append({"file": "cases.json", "format": "manual"}), "Không biết trạng thái `maybe`"),
            (lambda s: s["runs"][0]["parts"].append({"file": "cases2.json", "format": "manual"}), "Không thấy file"),
            (lambda s: s["runs"][0]["parts"][0].__setitem__("log", "nope.log"), "Không thấy file"),
            (lambda s: s["runs"][0]["parts"][0].__setitem__("scenarios", "webb"), "Project `webb` không có test nào"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for break_it, message in bad:
                spec = _spec(("run-1.json",))
                break_it(spec)
                stack, rnd = _round(root, spec, files)
                with self.assertRaises(ToolError) as caught:
                    report.build(stack, rnd)
                self.assertEqual(caught.exception.code, 2, message)
                self.assertIn(message, caught.exception.message)
            spec = _spec(("run-1.json",))
            spec["evidence"] = {"TC-A-001": ["mat.png"]}
            _write_json(rnd / "round.json", spec)
            with self.assertRaises(ToolError) as caught:
                report.build(stack, rnd)
            self.assertIn("Không thấy file", caught.exception.message)  # bằng chứng trỏ tới file không có

    def test_status_file_fills_the_dossier(self):
        status = {
            "stack": {"name": "demo", "project": "e2e-demo", "data_mode": "disposable", "source": "seed", "dataset": ""},
            "code": {"branch": "main", "commit": "abc1234", "dirty": 2},
            "overrides": {"SAMPLE_BUGS": "off"},  # status.json của vòng cũ còn ghi biến ghi đè
            "variants": [],
            "containers": [{"service": "db", "state": "running", "health": "healthy"}, {"service": "api", "state": "running", "health": "healthy"}],
            "apps": [{"service": "web", "url": "http://localhost:5180"}],
        }
        gate = {"ok": True, "lines": [{"name": "data", "ok": True, "detail": "disposable", "hint": "", "blocking": True}, {"name": "ngoài", "ok": True, "detail": "không gọi hệ thống ngoài", "hint": "", "blocking": False}]}
        spec = _spec(("run-1.json",))
        spec["runs"][0]["parts"][0]["log"] = "run-1.log"
        spec.update(status="status.json", code={"detail": "image build từ working tree"}, gate={"passed": True, "file": "gate.json", "again": ["gate-again-ok.txt", "gate-again-fail.txt", "ro.txt"]}, pipeline=[{"name": "Dựng stack", "ok": True, "detail": "9,7 s", "file": "up.txt"}])
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"run-1.json": _pw_file([_pw_spec("TC-A-001: A")]), "status.json": status, "gate.json": gate})
            for name, text in (("up.txt", "OK   up\n"), ("run-1.log", "…\n"), ("gate-again-ok.txt", "OK   cổng          đạt 2/2 dòng\n"), ("gate-again-fail.txt", "FAIL  cổng          bị chặn ở: queue\n"), ("ro.txt", "something else\n")):
                (rnd / name).write_text(text, encoding="utf-8")
            model = report.build(stack, rnd)
            page = report_html.render(model)
        rows = dict(model["core"])
        self.assertEqual(rows["Code"], "main @ abc1234 · 2 file đổi chưa commit · image build từ working tree")
        self.assertEqual([rows[k] for k in ("Stack", "Dữ liệu", "Dịch vụ", "App")], ["demo · project e2e-demo", "disposable · nguồn seed", "2/2 đang chạy: db healthy, api healthy", "web → http://localhost:5180"])
        self.assertNotIn("Biến ghi đè", rows)  # báo cáo không có dòng này, kể cả khi file status cũ còn ghi overrides
        self.assertEqual((model["gate"]["summary"], [a["ok"] for a in model["gate"]["again"]]), ("đạt 2/2 dòng", [True, False, None]))
        self.assertEqual([(s["name"], s["file"]) for s in model["pipeline"]], [("Dựng stack", "up.txt")])
        self.assertEqual(model["artifacts"][0]["path"], "gate-again-fail.txt")
        _has(page, "main @ abc1234", "Các lần chạy cổng trong vòng", "không rõ", '<option value="a">Nhóm</option>', ">log</a>")
        self.assertNotIn("Bước chuẩn bị", page)  # không có setup project thì không có mục này
        self.assertNotIn("Biến ghi đè", page)
        self.assertEqual(_unbalanced(page), [])

    def test_unknown_tags_are_reported(self):
        spec = _spec(("run-1.json",))
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"run-1.json": _pw_file([_pw_spec("TC-A-001: A @auth @money")])})
            with contextlib.redirect_stdout(io.StringIO()) as out:
                report.run(stack)
            page = (rnd / "report.html").read_text(encoding="utf-8")
            self.assertEqual(report.build(stack, rnd)["unknown_tags"], ["@money"])
        self.assertIn("Tag `@money` chưa có chú thích ở `badges` của round.json", out.getvalue())
        _has(page, "Chưa có chú thích trong round.json")

    def test_files_outside_the_round_dir(self):
        spec = _spec(("run-1.json", "run-2.json"))
        spec["gate"] = {"passed": True, "file": "../playwright/gate.json", "again": ["../playwright/gate-mid.txt"]}
        spec["evidence"] = {"TC-A-001": ["../playwright/shot.png", "data-after.txt"]}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stack, rnd = _round(root, spec, {"run-1.json": _pw_file([_pw_spec("TC-A-001: A")]), "run-2.json": _pw_file([_pw_spec("TC-A-001: A")])})
            shared = rnd.parent / "playwright"  # chỗ bộ suite ghi kết quả: ngoài thư mục vòng, cùng cấp với `round-…`
            shared.mkdir()
            _write_json(shared / "gate.json", {"ok": True, "lines": []})
            (shared / "gate-mid.txt").write_text("OK   cổng          đạt 7/7 dòng\n", encoding="utf-8")
            (shared / "shot.png").write_bytes(b"\x89PNG" + b"0" * 500)
            (rnd / "data-after.txt").write_text("users 4\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                report.run(stack, str(rnd))
            pages = [(rnd / "report.html").read_text(encoding="utf-8"), (root / "demo" / "e2e-results" / "latest" / "report.html").read_text(encoding="utf-8")]
            self.assertEqual(sorted(p.name for p in (rnd / "evidence" / "TC-A-001").iterdir()), ["shot.png"])
            for base, page, gate_href in zip((rnd, root / "demo" / "e2e-results" / "latest"), pages, ("../playwright/gate.json", "../2026-12/23/playwright/gate.json")):
                hrefs = [h for h in report_html.re.findall(r'href="([^"]+)"', page) if not h.startswith(("#", "data:"))]
                self.assertTrue(hrefs)
                for href in hrefs:  # link tính từ vị trí của file HTML nên cả hai bản đều mở được
                    self.assertTrue((base / unquote(href)).exists(), "%s → %s" % (base.name, href))
                _has(page, 'href="%s"' % gate_href, "data:image/png;base64,")  # ảnh chép về vòng rồi mới nhúng
            _has(pages[0], 'href="evidence/TC-A-001/shot.png"')
            _has(pages[1], 'href="../2026-12/23/round-0031/evidence/TC-A-001/shot.png"')

    def test_real_playwright_nesting_and_interleaved_suites(self):
        # Playwright bọc mỗi file trong một suite mang đúng tên file; lượt smoke và lượt còn lại xen kẽ các suite.
        def wrapped(name, describe, role, specs):
            inner = {"title": role, "file": name, "specs": specs, "suites": []}
            return {"title": name, "file": name, "specs": [], "suites": [{"title": describe, "file": name, "specs": [], "suites": [inner]}]}

        run = {
            "stats": {"startTime": "2026-12-22T17:36:37.910Z", "duration": 3800},
            "suites": [
                wrapped("sign-in.spec.ts", "Đăng nhập, đăng xuất và phiên @auth @web", "Người chưa đăng nhập", [_pw_spec("TC-AUTH-001: Việc A @auth", file="sign-in.spec.ts")]),
                wrapped("task-complete.spec.ts", "Đánh dấu hoàn thành @complete @web", "Người dùng danh sách trống", [_pw_spec("TC-DONE-001: Việc D @complete", file="task-complete.spec.ts")]),
                wrapped("sign-in.spec.ts", "Đăng nhập, đăng xuất và phiên @auth @web", "Người dùng có dữ liệu seed", [_pw_spec("TC-AUTH-002: Việc B @auth", file="sign-in.spec.ts")]),
            ],
        }
        spec = _spec(("run-1.json", "run-2.json"))
        spec["badges"]["@complete"] = "Đánh dấu hoàn thành"
        spec["code"] = {"branch": "feat", "commit": "abc1234"}
        with tempfile.TemporaryDirectory() as tmp:
            stack, rnd = _round(pathlib.Path(tmp), spec, {"run-1.json": run, "run-2.json": run})
            model = report.build(stack, rnd)
            page = report_html.render(model)
        self.assertEqual(
            [(g["key"], g["title"], [sc["id"] for sc in g["cases"]]) for g in model["groups"]],
            [("sign-in", "Đăng nhập, đăng xuất và phiên", ["TC-AUTH-001", "TC-AUTH-002"]), ("task-complete", "Đánh dấu hoàn thành", ["TC-DONE-001"])],
        )
        self.assertEqual([model["counts"][k] for k in ("full", "partial", "failed", "notrun")], [3, 0, 0, 0])
        _has(page, "sign-in.spec.ts:10 · Người dùng có dữ liệu seed", "task-complete.spec.ts:10 · Người dùng danh sách trống", "feat @ abc1234")
        self.assertEqual(_unbalanced(page), [])


if __name__ == "__main__":
    unittest.main()
