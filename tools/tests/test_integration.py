"""Kiểm thử có Docker thật: chạy tools/stack trên `sample/` và trên fixture `shared`.

- State của tools ghi vào thư mục tạm, không đụng state thật trên máy.
- Chạy trên sample sẽ tạo lại dữ liệu của sample (dữ liệu test dùng-xong-bỏ). Stack đang bật sẵn thì
  bật lại ở cuối, còn lại thì tắt.
- Bỏ qua toàn bộ khi máy không có Docker daemon.

Chạy: `tools/test`, hoặc `tools/test --fast` để chỉ chạy test không cần Docker.
"""

import atexit
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
CLI = str(TOOLS / "stack")
SAMPLE = str(TOOLS.parent / "sample")
SHARED = str(TOOLS / "tests" / "fixtures" / "shared")
STATE_DIR = tempfile.mkdtemp(prefix="e2e-stack-test-")
atexit.register(shutil.rmtree, STATE_DIR, ignore_errors=True)  # dọn thư mục state tạm khi thoát


def docker_ready():
    try:
        p = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


def stack(*args, timeout=900, extra_env=None):
    """Chạy `tools/stack ...`. Trả (mã thoát, output gộp stdout và stderr). `extra_env`: biến export cho lệnh."""
    env = dict(os.environ, E2E_STACK_STATE_DIR=STATE_DIR)
    env.pop("E2E_STACK_DEBUG", None)
    env.pop("SAMPLE_BUGS", None)  # công tắc của sample chỉ đến từ `.env` hoặc từ `extra_env` của từng phép thử
    env.update(extra_env or {})
    p = subprocess.run([sys.executable, CLI] + list(args), cwd=str(TOOLS.parent), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def sql(query):
    return stack("exec", "db", "--", "psql", "-U", "sample", "-d", "sample", "-At", "-c", query)[1].strip()


@unittest.skipUnless(docker_ready(), "cần Docker daemon")
class SampleStack(unittest.TestCase):
    was_up = False

    @classmethod
    def setUpClass(cls):
        rc, out = stack("status", "--json")
        cls.was_up = rc == 0 and any(c["state"] == "running" for c in json.loads(out)["containers"])
        stack("down")

    def test_01_list_and_info(self):
        rc, out = stack("list")
        self.assertEqual(rc, 0)
        self.assertIn("sample", out)
        rc, out = stack("info")
        self.assertEqual(rc, 0, out)
        for text in ("Cổng", "variant bugs-on", "lệnh `run health`:"):
            self.assertIn(text, out)

    def test_02_up(self):
        rc, out = stack("up")
        self.assertEqual(rc, 0, out)
        for text in ("Tạo lại dữ liệu test", "đạt", "sẵn sàng để chạy test", "http://localhost:"):
            self.assertIn(text, out)

    def test_03_status_and_gate_json(self):
        rc, out = stack("status", "--json")
        self.assertEqual(rc, 0, out)
        status = json.loads(out)
        self.assertTrue(status["ready"])
        self.assertEqual([c["service"] for c in status["containers"]], ["db", "api", "web"])
        self.assertTrue(all(c["state"] == "running" and c["health"] == "healthy" for c in status["containers"]))
        web = status["containers"][2]
        self.assertEqual(status["apps"], [{"service": "web", "url": "http://localhost:%d" % web["ports"][0][1], "health": "/api/health"}])
        rc, out = stack("gate")
        self.assertEqual(rc, 0, out)
        self.assertIn("đạt 7/7", out)
        rc, out = stack("gate", "--json")
        gate = json.loads(out)
        self.assertTrue(gate["ok"])
        self.assertEqual([line["name"] for line in gate["lines"]], ["data", "services", "seed users", "seed tasks", "ngoài", "env", "variant"])

    def test_04_exec_logs_and_custom_command(self):
        self.assertEqual(sql("select count(*) from tasks"), "30")
        rc, _ = stack("exec", "db", "--", "false")
        self.assertEqual(rc, 1)
        rc, out = stack("exec", "db")
        self.assertEqual(rc, 2)
        rc, out = stack("logs", "db", "--tail", "5")
        self.assertEqual(rc, 0)
        rc, out = stack("run", "health")
        self.assertEqual(rc, 0, out)
        self.assertIn("HTTP 200", out)
        rc, _ = stack("run", "nope")
        self.assertEqual(rc, 2)

    def test_05_stop_start_and_blocked_gate(self):
        rc, _ = stack("stop", "db")
        self.assertEqual(rc, 0)
        rc, out = stack("gate")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL services", out)
        rc, out = stack("status", "--json")
        self.assertFalse(json.loads(out)["ready"])
        rc, out = stack("start", "infra")
        self.assertEqual(rc, 0)
        rc, out = stack("gate")
        self.assertEqual(rc, 0)
        rc, _ = stack("start", "app")  # api của sample chết theo khi db mất: bật lại cả nhóm app
        self.assertEqual(rc, 0)
        rc, out = stack("stop", "web")  # truyền tên thì chỉ tắt đúng service đó
        self.assertEqual(rc, 0)
        self.assertIn("đã tắt web", out)
        rc, out = stack("status", "--json")
        self.assertEqual({c["service"]: c["state"] for c in json.loads(out)["containers"]}, {"db": "running", "api": "running", "web": "exited"})
        rc, _ = stack("start", "app")
        self.assertEqual(rc, 0)
        rc, _ = stack("start", "nope")
        self.assertEqual(rc, 2)

    def test_06_variable_comes_from_env_only(self):
        """Tools không ghi biến vào state: SAMPLE_BUGS chỉ đến từ `.env` của stack hay từ shell."""
        rc, out = stack("env", "--env", "SAMPLE_BUGS=off")
        self.assertEqual(rc, 2)
        self.assertIn("Không còn lệnh `env`", out)
        rc, out = stack("up", "--variant", "bugs-on", "--yes")
        self.assertEqual(rc, 2)
        env_file = pathlib.Path(SAMPLE) / ".env"
        pinned = next((line.partition("=")[2].strip() for line in env_file.read_text(encoding="utf-8").splitlines() if line.startswith("SAMPLE_BUGS=")), "off")
        flipped = "on" if pinned == "off" else "off"
        # Biến export trong shell đứng trước `.env`: container nhận ở lệnh `start` kế tiếp.
        rc, out = stack("start", "app", extra_env={"SAMPLE_BUGS": flipped})
        self.assertEqual(rc, 0, out)
        rc, out = stack("exec", "api", "--", "printenv", "SAMPLE_BUGS")
        self.assertEqual(out.strip(), flipped)
        rc, out = stack("gate", extra_env={"SAMPLE_BUGS": flipped})
        self.assertEqual(rc, 0, out)
        self.assertIn("SAMPLE_BUGS=%s" % flipped, out)
        self.assertIn("đang bật: %s" % ("bugs-on" if flipped == "on" else "không variant nào"), out)
        # Chạy cổng với env của stack: container còn giữ giá trị cũ thì cổng chặn.
        rc, out = stack("gate")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL env", out)
        self.assertIn("api: SAMPLE_BUGS=%s" % flipped, out)
        rc, out = stack("start", "app")
        self.assertEqual(rc, 0, out)
        rc, out = stack("exec", "api", "--", "printenv", "SAMPLE_BUGS")
        self.assertEqual(out.strip(), pinned)
        rc, out = stack("status", "--json")
        status = json.loads(out)
        self.assertNotIn("overrides", status)
        self.assertEqual((status["env"], status["variants"]), ({"SAMPLE_BUGS": pinned}, ["bugs-on"] if pinned == "on" else []))
        rc, out = stack("gate")
        self.assertEqual(rc, 0, out)

    def test_07_fresh_reset(self):
        rc, out = stack("reset", "--fresh")
        self.assertEqual(rc, 0, out)
        self.assertIn("đã xoá e2e-sample_db-data", out)
        self.assertEqual(sql("select count(*) from users"), "2")

    def test_08_errors(self):
        rc, out = stack("switch", "x")
        self.assertEqual(rc, 2)
        rc, out = stack("no-such-stack", "status")
        self.assertEqual((rc, "Không tìm thấy stack" in out), (2, True))
        rc, _ = stack("bogus")
        self.assertEqual(rc, 2)

    @classmethod
    def tearDownClass(cls):
        stack("up" if cls.was_up else "down")


@unittest.skipUnless(docker_ready(), "cần Docker daemon")
class SharedStack(unittest.TestCase):
    def test_01_dev_data_is_blocked(self):
        rc, out = stack(SHARED, "info")
        self.assertEqual(rc, 0, out)
        self.assertIn("compose.extra.yml", out)
        rc, out = stack(SHARED, "status", "--json")
        self.assertFalse(json.loads(out)["data_is_test"])
        rc, out = stack(SHARED, "reset", "--yes")
        self.assertEqual(rc, 1)
        self.assertIn("dữ liệu `dev`", out)
        rc, out = stack(SHARED, "gate")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL data", out)

    def test_02_switch_needs_yes(self):
        rc, _ = stack(SHARED, "switch", "e2e")
        self.assertEqual(rc, 2)

    def test_03_switch_reset_and_gate(self):
        rc, out = stack(SHARED, "switch", "e2e", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("dữ liệu test", out)
        rc, out = stack(SHARED, "status", "--json")
        self.assertTrue(json.loads(out)["data_is_test"])
        rc, out = stack(SHARED, "reset", "--yes")
        self.assertEqual(rc, 0, out)
        rc, out = stack(SHARED, "gate")
        self.assertEqual(rc, 0, out)

    def test_04_up_runs_hooks_and_custom_command(self):
        rc, _ = stack(SHARED, "up")
        self.assertEqual(rc, 2)
        rc, out = stack(SHARED, "up", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("hook-up-before", out)
        self.assertIn("hook-up-after", out)
        rc, out = stack(SHARED, "run", "ping")
        self.assertEqual(rc, 0, out)
        self.assertIn("· 3", out)
        rc, out = stack(SHARED, "status", "--json")
        db = next(c for c in json.loads(out)["containers"] if c["service"] == "db")
        self.assertTrue(db["ports"] and db["ports"][0][1] > 0)

    def test_05_up_returns_to_test_data_and_refuses_destructive_flags(self):
        rc, _ = stack(SHARED, "switch", "dev", "--yes")
        self.assertEqual(rc, 0)
        rc, out = stack(SHARED, "gate")
        self.assertEqual(rc, 1)
        rc, out = stack(SHARED, "up", "--yes")
        self.assertEqual(rc, 0, out)
        self.assertIn("dataset `e2e`", out)
        rc, _ = stack(SHARED, "reset", "--fresh", "--yes")
        self.assertEqual(rc, 2)
        rc, _ = stack(SHARED, "down", "--volumes", "--yes")
        self.assertEqual(rc, 2)

    @classmethod
    def tearDownClass(cls):
        stack(SHARED, "down")


if __name__ == "__main__":
    unittest.main()
