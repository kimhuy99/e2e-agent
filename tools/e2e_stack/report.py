"""Báo cáo HTML của một vòng E2E: đọc `round.json` và kết quả các lần chạy trong thư mục vòng, dựng một file offline.

Tài liệu: tools/README.md, mục Báo cáo HTML.
"""

import base64
import glob
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta

from . import report_html as view
from .ui import ToolError, bad, doing, emit, item, ok, since, warn

RESULTS = "e2e-results"
ROUND_FILE = "round.json"
REPORT_FILE = "report.html"
LATEST = "latest"
EVIDENCE = "evidence"
IMAGE_BUDGET = (400 * 1024, 20, 5 * 1024 * 1024)  # ảnh nhúng: byte tối đa mỗi ảnh, số ảnh tối đa, tổng byte tối đa
RANK = {"none": 0, "blocked": 1, "skip": 2, "pass": 3, "flake": 4, "fail": 5}  # một kịch bản chạy ở hai phần của cùng một lần: kết quả xấu nhất thắng
PLAYWRIGHT_STATE = {"expected": "pass", "unexpected": "fail", "flaky": "flake"}
NOT_RUN = {"blocked": "blocked", "skipped": "skip"}
CASE_ID = re.compile(r"^\s*([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+)\s*:\s*(.+)$", re.S)
SUITE_SUFFIX = re.compile(r"\.(spec|test|e2e)$", re.I)
TAG = re.compile(r"(?<![\w@])@[A-Za-z0-9][A-Za-z0-9_\-]*")
SAFE = re.compile(r"[^\w.\-]+")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
GATE_LAST = re.compile(r"^\S+\s+cổng\s+(đạt|bị chặn)", re.M)


def outcome(states):
    """Trạng thái gộp của một kịch bản qua các lần chạy: đạt hết, đạt một phần, chưa đạt, hay không chạy đủ."""
    if states and all(state == "pass" for state in states):
        return "full"
    if any(state in ("fail", "flake") for state in states):
        return "partial" if "pass" in states else "failed"
    return "notrun"


# ---------- đọc round.json ----------


def _json(path, where):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise ToolError("Không đọc được `%s`: %s (%s)" % (path, e.strerror or e, where), 2)
    except ValueError as e:
        raise ToolError("`%s` không phải JSON hợp lệ: %s (%s)" % (path, e, where), 2)


def _need(obj, key, where):
    if not isinstance(obj, dict) or key not in obj:
        raise ToolError("`%s` thiếu `%s`" % (where, key), 2, hint="Hợp đồng của round.json: tools/README.md, mục Báo cáo HTML.")
    return obj[key]


def _text(value, where):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        raise ToolError("`%s` phải là chuỗi" % where, 2)
    return str(value)


def _bool(value, where):
    if not isinstance(value, bool):
        raise ToolError("`%s` phải là true hoặc false" % where, 2)
    return value


def _list(value, where):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ToolError("`%s` phải là danh sách" % where, 2)
    return value


def _object(value, where):
    if not isinstance(value, dict):
        raise ToolError("`%s` phải là một object" % where, 2)
    return value


def _rows(value, where):
    """Danh sách [nhãn, giá trị] của một nhóm hồ sơ."""
    rows = []
    for i, row in enumerate(_list(value, where)):
        if not isinstance(row, list) or len(row) != 2:
            raise ToolError("`%s[%d]` phải là cặp [nhãn, giá trị]" % (where, i), 2)
        rows.append((_text(row[0], "%s[%d]" % (where, i)), _text(row[1], "%s[%d]" % (where, i))))
    return rows


def _path(round_dir, value):
    return os.path.normpath(value if os.path.isabs(value) else os.path.join(round_dir, value))


def _rel(path, base):
    return os.path.relpath(path, base).replace(os.sep, "/")


def _read(path, where):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError as e:
        raise ToolError("Không đọc được `%s`: %s (%s)" % (path, e.strerror or e, where), 2)


def _file(round_dir, value, where):
    """File mà round.json trỏ tới và bắt buộc phải có (log, bằng chứng…): trả đường dẫn tương đối với thư mục vòng."""
    path = _path(round_dir, _text(value, where))
    if not os.path.isfile(path):
        raise ToolError("Không thấy file `%s` (%s)" % (path, where), 2)
    return _rel(path, round_dir)


def _moment(value):
    """Thời điểm ISO 8601 của runner (UTC) thành datetime naive theo giờ local, cùng kiểu với `_started`; None nếu không đọc được."""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


# ---------- kết quả của runner ----------


def _steps(node, depth=0):
    """Các bước `test.step` của một kết quả, phẳng, bỏ bước hook và fixture."""
    out = []
    for step in node.get("steps") or []:
        if step.get("category") in ("hook", "fixture.setup", "fixture.teardown"):
            continue
        out.append(
            {
                "title": str(step.get("title") or ""),
                "ok": not step.get("error"),
                "duration_ms": int(step.get("duration") or 0),
                "depth": depth,
                "error": str((step.get("error") or {}).get("message") or ""),
            }
        )
        out += _steps(step, depth + 1)
    return out


def _attachments(result):
    out = []
    for att in result.get("attachments") or []:
        if att.get("path"):
            out.append({"name": str(att.get("name") or "artifact"), "path": att["path"], "content_type": str(att.get("contentType") or "")})
    return out


def _playwright_tests(data):
    """Mọi test trong file JSON của Playwright: (project, spec, test, tiêu đề các suite cha, file của suite)."""
    out = []

    def walk(suite, titles):
        for spec in suite.get("specs") or []:
            for test in spec.get("tests") or []:
                out.append((str(test.get("projectName") or ""), spec, test, titles, str(suite.get("file") or "")))
        for child in suite.get("suites") or []:
            walk(child, titles + [str(child.get("title") or "")])

    for suite in data.get("suites") or []:
        walk(suite, [str(suite.get("title") or "")])
    return out


def _playwright_case(project, spec, test, titles, suite_file):
    results = test.get("results") or []
    last = results[-1] if results else {}
    status = str(test.get("status") or "unexpected")
    state = PLAYWRIGHT_STATE.get(status, "none" if status == "skipped" else "fail")
    if state == "pass" and not results:
        state = "none"  # runner đánh dấu đạt mà không có kết quả nào: coi như không chạy
    title = str(spec.get("title") or "")
    match = CASE_ID.match(title)
    annotations = list(spec.get("annotations") or []) + list(test.get("annotations") or [])
    # Playwright bọc mỗi file trong một suite mang đúng tên file; dưới nó là describe của suite, rồi describe vai trò.
    file = str(spec.get("file") or suite_file)
    names = [TAG.sub("", t).strip() for t in titles]
    at = next((i for i, name in enumerate(names) if name and name != os.path.basename(file)), None)
    return {
        "id": match.group(1) if match else "",
        "title": TAG.sub("", match.group(2) if match else title).strip(),
        "suite": SUITE_SUFFIX.sub("", os.path.splitext(os.path.basename(file))[0]),  # sign-in.spec.ts → sign-in
        "suite_title": names[at] if at is not None else "",
        "path": " › ".join(names[at + 1 :]) if at is not None else "",  # các describe lồng bên trong: thường là vai trò
        "file": file,
        "line": int(spec.get("line") or 0),
        "tags": TAG.findall(title) or TAG.findall(" ".join(titles)),
        "description": str(next((a.get("description") for a in annotations if a.get("type") == "description" and a.get("description")), "")),
        "state": state,
        "duration_ms": int(last.get("duration") or 0),
        "steps": _steps(last),
        "error": ANSI.sub("", str((last.get("error") or {}).get("message") or "")),
        "attachments": _attachments(last),
        "attempts": len(results),
        "reason": "",
    }


def _playwright(path, part, where):
    """File JSON của Playwright: (kịch bản, bước chuẩn bị, bắt đầu, thời lượng ms). Kịch bản là test của project `scenarios`."""
    data = _json(path, where)
    if not isinstance(data, dict) or not isinstance(data.get("suites"), list):
        raise ToolError("`%s` không giống file JSON của Playwright (thiếu `suites`) (%s)" % (path, where), 2)
    chosen = part.get("scenarios")
    projects = set(map(str, chosen)) if isinstance(chosen, list) else set([str(chosen)]) if chosen is not None else None
    cases, setups, found = [], [], set()
    for project, spec, test, titles, suite_file in _playwright_tests(data):
        found.add(project)
        case = _playwright_case(project, spec, test, titles, suite_file)
        (cases if projects is None or project in projects else setups).append(case)
    if projects and not (projects & found):  # ghi sai tên project ở `scenarios` thì báo rõ, không để báo cáo rỗng
        raise ToolError("Project `%s` không có test nào trong `%s`; file có các project: %s" % ("`, `".join(sorted(projects)), path, ", ".join(sorted(found)) or "không có"), 2)
    stats = data.get("stats") or {}
    return cases, setups, _moment(stats.get("startTime")), int(stats.get("duration") or 0)


def _manual(path, where, round_dir):
    """Danh sách kết quả do agent ghi khi tự điều khiển trình duyệt: mỗi phần tử là một kịch bản. `evidence` tính từ thư mục vòng."""
    rows = _json(path, where)
    if not isinstance(rows, list):
        raise ToolError("`%s` (format `manual`) phải là một danh sách kịch bản (%s)" % (path, where), 2)
    cases = []
    for i, row in enumerate(rows):
        rw = "%s[%d]" % (where, i)
        _object(row, rw)
        state = str(row.get("status") or "pass")
        if state not in ("pass", "fail", "flake", "skip", "blocked"):
            raise ToolError("Không biết trạng thái `%s` ở %s.status (pass, fail, flake, skip, blocked)" % (state, rw), 2)
        steps = []
        for j, step in enumerate(_list(row.get("steps"), rw + ".steps")):
            _object(step, "%s.steps[%d]" % (rw, j))
            steps.append(
                {
                    "title": _text(step.get("title"), "%s.steps[%d].title" % (rw, j)),
                    "ok": step.get("ok", True) is not False,
                    "duration_ms": int(step.get("duration_ms") or 0),
                    "depth": 0,
                    "error": _text(step.get("error"), "%s.steps[%d].error" % (rw, j)),
                }
            )
        cases.append(
            {
                "id": _text(row.get("id"), rw + ".id"),
                "title": _text(_need(row, "title", rw), rw + ".title"),
                "suite": _text(row.get("suite"), rw + ".suite") or "kịch bản",
                "suite_title": _text(row.get("suite_title"), rw + ".suite_title"),
                "file": _text(row.get("file"), rw + ".file"),
                "path": _text(row.get("path"), rw + ".path"),
                "line": 0,
                "tags": [tag for tag in (_text(tag, rw + ".tags") for tag in _list(row.get("tags"), rw + ".tags")) if tag],
                "description": _text(row.get("description"), rw + ".description"),
                "state": state,
                "duration_ms": int(row.get("duration_ms") or 0),
                "steps": steps,
                "error": _text(row.get("error"), rw + ".error"),
                "attachments": [{"name": os.path.basename(p), "path": p, "content_type": ""} for p in (_file(round_dir, v, rw + ".evidence") for v in _list(row.get("evidence"), rw + ".evidence"))],
                "attempts": 1,
                "reason": _text(row.get("reason"), rw + ".reason"),
            }
        )
    return cases, [], None, 0


# ---------- cổng, hồ sơ, artifact ----------


def _gate(round_dir, spec):
    gate_spec = _need(spec, "gate", "round.json")
    passed = _bool(_need(gate_spec, "passed", "gate"), "gate.passed")
    lines, source = None, ""
    if gate_spec.get("file"):
        source = _rel(_path(round_dir, _text(gate_spec["file"], "gate.file")), round_dir)
        data = _json(os.path.join(round_dir, source), "gate.file")
        if isinstance(data, dict) and isinstance(data.get("lines"), list):
            lines = [
                {
                    "name": _text(line.get("name"), "gate.file: lines"),
                    "ok": line.get("ok") is not False,
                    "detail": _text(line.get("detail"), "gate.file: lines"),
                    "hint": _text(line.get("hint"), "gate.file: lines"),
                    "blocking": line.get("blocking") is not False,
                }
                for line in data["lines"]
                if isinstance(line, dict)
            ]
    if gate_spec.get("summary"):
        summary = _text(gate_spec["summary"], "gate.summary")
    elif lines:
        good = len([line for line in lines if line["ok"]])
        summary = "đạt %d/%d dòng" % (good, len(lines)) if passed else "bị chặn ở: " + ", ".join(line["name"] for line in lines if not line["ok"])
    else:
        summary = "đạt" if passed else "bị chặn"
    again = []
    for i, value in enumerate(_list(gate_spec.get("again"), "gate.again")):
        aw = "gate.again[%d]" % i
        path = _path(round_dir, _text(value, aw))
        found = GATE_LAST.search(_read(path, aw))
        again.append({"path": _rel(path, round_dir), "ok": found.group(1) == "đạt" if found else None})
    return {"passed": passed, "summary": summary, "lines": lines, "file": source, "again": again}


def _status(round_dir, spec):
    """Các dòng hồ sơ đọc từ file JSON của `status`: stack, code, dữ liệu, biến, dịch vụ, app."""
    if not spec.get("status"):
        return []
    data = _json(_path(round_dir, _text(spec["status"], "status")), "status")
    if not isinstance(data, dict):
        raise ToolError("`status` phải trỏ tới file JSON của lệnh `status`", 2)
    stack, code, rows = data.get("stack") or {}, data.get("code") or {}, []
    rows.append(("Stack", "%s · project %s" % (stack.get("name") or "?", stack.get("project") or "?")))
    if code:
        rows.append(("Code", "%s @ %s%s" % (code.get("branch") or "?", code.get("commit") or "?", " · %s file đổi chưa commit" % code["dirty"] if code.get("dirty") else "")))
    rows.append(("Dữ liệu", "%s · nguồn %s%s" % (stack.get("data_mode") or "?", stack.get("source") or "?", " · dataset %s" % stack["dataset"] if stack.get("dataset") else "")))
    overrides = data.get("overrides") or {}
    rows.append(("Biến ghi đè", ", ".join("%s=%s" % pair for pair in sorted(overrides.items())) or "không có"))
    variants = data.get("variants") or []
    if variants:
        rows.append(("Variant đang bật", ", ".join(str(v) for v in variants)))
    containers = [c for c in data.get("containers") or [] if not c.get("oneoff")]
    running = [c for c in containers if c.get("state") == "running"]
    rows.append(
        (
            "Dịch vụ",
            "%d/%d đang chạy" % (len(running), len(containers))
            + (": " + ", ".join("%s %s" % (c.get("service"), c.get("health") or "") for c in running) if running else ""),
        )
    )
    apps = data.get("apps") or []
    if apps:
        rows.append(("App", " · ".join("%s → %s" % (a.get("service"), a.get("url")) for a in apps)))
    return rows


def _clock(value, where):
    """Giờ local do round.json ghi: `YYYY-MM-DD HH:MM[:SS]`, naive như thời điểm đọc từ runner."""
    for form in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(value, form)
        except ValueError:
            continue
    raise ToolError("`%s` phải có dạng `YYYY-MM-DD HH:MM` (đọc được: `%s`)" % (where, value), 2)


def _started(round_dir, spec):
    """Giờ local bắt đầu vòng: do round.json ghi, hoặc đọc từ đường dẫn `…/<YYYY-MM>/<DD>/round-<giờ><phút>`."""
    value = _text(spec.get("started"), "started")
    if value:
        return _clock(value, "started")
    name = os.path.basename(round_dir)  # round-<giờ><phút>
    day = os.path.basename(os.path.dirname(round_dir))  # <DD>
    month = os.path.basename(os.path.dirname(os.path.dirname(round_dir)))  # <YYYY-MM>
    match = re.match(r"^round-(\d{2})(\d{2})$", name)
    if match and re.match(r"^\d{4}-\d{2}$", month) and re.match(r"^\d{2}$", day):
        try:
            return datetime.strptime("%s-%s %s%s" % (month, day, match.group(1), match.group(2)), "%Y-%m-%d %H%M")
        except ValueError:
            pass
    return datetime.fromtimestamp(os.path.getmtime(os.path.join(round_dir, ROUND_FILE))).replace(microsecond=0)


def _keep(round_dir, src, folder):
    """Artifact nằm ngoài thư mục vòng thì chép vào `evidence/<kịch bản>/<lần>/`. Trả đường dẫn tương đối kiểu POSIX, rỗng nếu mất file."""
    src = os.path.abspath(src)
    if not os.path.isfile(src):
        return ""
    rel = os.path.relpath(src, round_dir)
    if not rel.startswith(".."):
        return rel.replace(os.sep, "/")
    name = SAFE.sub("_", os.path.basename(src)) or "artifact"
    stem, ext = os.path.splitext(name)
    dest_dir = os.path.join(round_dir, EVIDENCE, *[SAFE.sub("_", part) or "_" for part in folder])
    os.makedirs(dest_dir, exist_ok=True)
    dest, n = os.path.join(dest_dir, name), 2
    while os.path.exists(dest) and os.path.getsize(dest) != os.path.getsize(src):
        dest = os.path.join(dest_dir, "%s-%d%s" % (stem, n, ext))
        n += 1
    if not os.path.exists(dest):
        shutil.copy2(src, dest)
    return _rel(dest, round_dir)


def _is_image(rel):
    return (mimetypes.guess_type(rel)[0] or "").startswith("image/")


def _data_uri(path, budget):
    """Ảnh đủ nhỏ thì nhúng; quá ngân sách thì trả None để báo cáo chỉ đưa link."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return None
    if size > IMAGE_BUDGET[0] or budget[0] >= IMAGE_BUDGET[1] or budget[1] + size > IMAGE_BUDGET[2]:
        return None
    with open(path, "rb") as f:
        body = base64.b64encode(f.read()).decode("ascii")
    budget[0] += 1
    budget[1] += size
    return "data:%s;base64,%s" % (mimetypes.guess_type(path)[0] or "image/png", body)


def _artifacts(round_dir):
    out = []
    for base, dirs, files in os.walk(round_dir):
        dirs.sort()
        for name in sorted(files):
            if name.startswith(".") or name == REPORT_FILE:
                continue
            path = os.path.join(base, name)
            out.append({"path": _rel(path, round_dir), "size": os.path.getsize(path)})
    return out


# ---------- dựng mô hình của vòng ----------


def _empty_case(state, reason=""):
    return {"state": state, "reason": reason, "steps": [], "attachments": [], "error": "", "duration_ms": 0, "attempts": 0, "part": ""}


def _new_scenario(key, case):
    return {
        "key": key,
        "id": case["id"],
        "title": case["title"],
        "suite": case["suite"],
        "suite_title": case["suite_title"],
        "file": case["file"],
        "path": case.get("path", ""),
        "line": case.get("line", 0),
        "tags": list(case["tags"]),
        "description": case["description"],
        "reason": "",
        "order": None,
        "runs": {},
    }


def _result(scenarios, case, run_label, part_label):
    """Ghi kết quả một lượt chạy của một kịch bản; kịch bản chưa có thì tạo mới."""
    key = case["id"] or "%s:%s" % (case["file"], case["line"])
    sc = scenarios.get(key)
    if sc is None:
        sc = scenarios[key] = _new_scenario(key, case)
        sc["order"] = len(scenarios) - 1
    for tag in case["tags"]:
        if tag not in sc["tags"]:
            sc["tags"].append(tag)
    sc["description"] = sc["description"] or case["description"]
    sc["suite_title"] = sc["suite_title"] or case["suite_title"]
    sc["path"] = sc["path"] or case.get("path", "")
    previous = sc["runs"].get(run_label)
    if previous is None or RANK[case["state"]] > RANK[previous["state"]]:
        case["part"] = part_label
        sc["runs"][run_label] = case


def build(stack, round_dir):
    """Đọc thư mục vòng, trả mô hình cho `report_html.render`. Artifact nằm ngoài thư mục vòng được chép vào `evidence/`."""
    round_dir = os.path.abspath(round_dir)
    spec = _object(_json(os.path.join(round_dir, ROUND_FILE), "round.json"), "round.json")
    scope = _text(_need(spec, "scope", "round.json"), "scope")
    data_spec = _need(spec, "data", "round.json")
    gate = _gate(round_dir, spec)
    code = spec.get("code") if isinstance(spec.get("code"), dict) else {}
    redactions = [str(v) for v in _list(spec.get("redact"), "redact")]

    scenarios, runs = {}, []
    for ri, run_spec in enumerate(_list(spec.get("runs"), "runs")):
        rw = "runs[%d]" % ri
        _object(run_spec, rw)
        label = _text(_need(run_spec, "label", rw), rw + ".label")
        if any(run["label"] == label for run in runs):
            raise ToolError("Nhãn `%s` dùng cho hai lần chạy ở %s" % (label, rw), 2)
        parts_spec = _list(_need(run_spec, "parts", rw), rw + ".parts")
        if not parts_spec:
            raise ToolError("`%s.parts` rỗng" % rw, 2)
        run = {"label": label, "parts": [], "start": None, "end": None}
        for pi, part_spec in enumerate(parts_spec):
            pw = "%s.parts[%d]" % (rw, pi)
            _object(part_spec, pw)
            fmt = _text(part_spec.get("format", "playwright"), pw + ".format")
            path = _path(round_dir, _text(_need(part_spec, "file", pw), pw + ".file"))
            if fmt == "playwright":
                cases, setups, start, duration = _playwright(path, part_spec, pw)
            elif fmt == "manual":
                cases, setups, start, duration = _manual(path, pw, round_dir)
            else:
                raise ToolError("Không biết format `%s` ở %s.format (playwright hoặc manual)" % (fmt, pw), 2)
            part = {
                "label": _text(part_spec.get("label"), pw + ".label") or os.path.basename(path),
                "file": _rel(path, round_dir),
                "format": fmt,
                "command": _text(part_spec.get("command"), pw + ".command"),
                "log": _file(round_dir, part_spec["log"], pw + ".log") if part_spec.get("log") else "",
                "setups": setups,
            }
            run["parts"].append(part)
            if start:
                run["start"] = start if run["start"] is None else min(run["start"], start)
                end = start + timedelta(milliseconds=duration)
                run["end"] = end if run["end"] is None else max(run["end"], end)
            for case in cases:
                _result(scenarios, case, label, part["label"])
        runs.append(run)

    for ni, row in enumerate(_list(spec.get("not_run"), "not_run")):
        nw = "not_run[%d]" % ni
        _object(row, nw)
        state = NOT_RUN.get(str(row.get("status") or "blocked"))
        if state is None:
            raise ToolError("Không biết `status` ở %s (blocked hoặc skipped)" % nw, 2)
        key = _text(row.get("id"), nw + ".id") or "not-run-%d" % ni
        reason = _text(row.get("reason"), nw + ".reason")
        sc = scenarios.get(key)
        if sc is None:
            sc = scenarios[key] = _new_scenario(
                key,
                {
                    "id": _text(row.get("id"), nw + ".id"),
                    "title": _text(_need(row, "title", nw), nw + ".title"),
                    "suite": _text(row.get("suite"), nw + ".suite") or "không chạy",
                    "suite_title": _text(row.get("suite_title"), nw + ".suite_title"),
                    "file": "",
                    "tags": [],
                    "description": "",
                },
            )
            sc["order"] = len(scenarios) - 1
        sc["not_run"] = state
        sc["reason"] = sc["reason"] or reason
        for run in runs:
            if row.get("run") in (None, run["label"]) and RANK[state] > RANK[(sc["runs"].get(run["label"]) or _empty_case("none"))["state"]]:
                sc["runs"][run["label"]] = _empty_case(state, reason)
    if not runs and gate["passed"]:
        raise ToolError("`runs` rỗng trong khi cổng đạt: vòng phải có ít nhất một lần chạy (hoặc ghi `gate.passed` là false)", 2)

    analysis = spec.get("analysis") if isinstance(spec.get("analysis"), dict) else {}
    for sc in scenarios.values():
        sc["states"] = [(sc["runs"].get(run["label"]) or _empty_case("none"))["state"] for run in runs]
        sc["status"] = outcome(sc["states"])
        sc["analysis"] = analysis.get(sc["id"]) if isinstance(analysis.get(sc["id"]), dict) else {}

    # Bằng chứng: artifact của runner và file do round.json trỏ tới, đều đưa về trong thư mục vòng; ảnh nhỏ thì nhúng.
    extra = spec.get("evidence") if isinstance(spec.get("evidence"), dict) else {}
    budget, embed = [0, 0], {}
    for sc in scenarios.values():
        files = []
        for run in runs:
            for att in (sc["runs"].get(run["label"]) or _empty_case("none")).get("attachments") or []:
                kept = _keep(round_dir, att["path"], (sc["id"] or sc["key"], run["label"]))
                if kept:
                    files.append(kept)
        for value in _list(extra.get(sc["id"]), "evidence.%s" % (sc["id"] or "?")):
            rel = _file(round_dir, value, "evidence.%s" % (sc["id"] or "?"))
            files.append(_keep(round_dir, os.path.join(round_dir, rel), (sc["id"] or sc["key"],)) if rel.startswith("..") else rel)
        sc["evidence"] = sorted(set(files))
        for rel in sc["evidence"]:
            if rel not in embed and _is_image(rel):
                embed[rel] = _data_uri(os.path.join(round_dir, rel), budget)

    badges = spec["badges"] if isinstance(spec.get("badges"), dict) else {}
    unknown = []
    for sc in scenarios.values():
        for tag in sc["tags"]:
            if tag not in badges and tag not in unknown:
                unknown.append(tag)

    counts = {"full": 0, "partial": 0, "failed": 0, "notrun": 0}
    # Bước chuẩn bị (cổng, đăng nhập…) lặp lại ở mỗi lượt chạy của một lần: đếm theo bước riêng biệt, không theo lượt.
    stats = {"attempts": 0, "passed": 0, "flaky": 0, "blocked": 0, "skipped": 0, "setup": len(set(case["title"] for part in (runs[0]["parts"] if runs else []) for case in part["setups"]))}
    for sc in scenarios.values():
        counts[sc["status"]] += 1
        stats["blocked"] += "blocked" in sc["states"] or sc.get("not_run") == "blocked"
        stats["skipped"] += sc["status"] == "notrun" and ("skip" in sc["states"] or sc.get("not_run") == "skipped")
        for run in runs:
            state = (sc["runs"].get(run["label"]) or _empty_case("none"))["state"]
            if state in ("pass", "fail", "flake"):
                stats["attempts"] += 1
                stats["passed"] += state == "pass"
                stats["flaky"] += state == "flake"
    for run in runs:
        states = [(sc["runs"].get(run["label"]) or _empty_case("none"))["state"] for sc in scenarios.values()]
        run["passed"] = states.count("pass")
        run["ran"] = len([s for s in states if s in ("pass", "fail", "flake")])
        run["ok"] = bool(states) and all(s == "pass" for s in states)
        run["setup_ok"] = all(case["state"] == "pass" for part in run["parts"] for case in part["setups"])

    if not gate["passed"]:
        verdict = "blocked"
    elif not scenarios:
        verdict = "empty"
    elif counts["full"] == len(scenarios):
        verdict = "pass"
    else:
        verdict = "fail"

    started = _started(round_dir, spec)
    # Giờ kết thúc: round.json ghi `ended` (sau khi kiểm dữ liệu, ghi nhận vòng), không thì lấy cuối lần chạy cuối.
    ended = _clock(_text(spec["ended"], "ended"), "ended") if spec.get("ended") else max([run["end"] for run in runs if run["end"]] or [None]) if runs else None
    # Nhóm theo khóa nhóm (mỗi suite một nhóm) dù các lượt chạy xen kẽ suite; thứ tự nhóm theo lần xuất hiện đầu tiên.
    groups, index = [], {}
    for sc in sorted(scenarios.values(), key=lambda s: s["order"]):
        if sc["suite"] not in index:
            index[sc["suite"]] = len(groups)
            groups.append({"key": sc["suite"], "title": sc["suite_title"] or sc["suite"], "cases": []})
        groups[index[sc["suite"]]]["cases"].append(sc)

    pipeline = []
    for i, step in enumerate(_list(spec.get("pipeline"), "pipeline")):
        pw = "pipeline[%d]" % i
        _object(step, pw)
        pipeline.append(
            {
                "name": _text(_need(step, "name", pw), pw + ".name"),
                "ok": _bool(_need(step, "ok", pw), pw + ".ok"),
                "detail": _text(step.get("detail"), pw + ".detail"),
                "file": _file(round_dir, step["file"], pw + ".file") if step.get("file") else "",
            }
        )
    if not pipeline and "pipeline" not in spec:
        pipeline = [dict(name="Cổng", ok=gate["passed"], detail=gate["summary"], file=gate["file"])]
        pipeline += [dict(name=run["label"], ok=run["ok"], detail="%d/%d đạt" % (run["passed"], len(scenarios)), file="") for run in runs]

    core = _status(round_dir, spec)
    if not core:
        core = [("Stack", "%s · %s" % (stack.name, stack.dir))]
    code_text = " @ ".join(str(v) for v in (code.get("branch"), code.get("commit")) if v) if code.get("branch") or code.get("commit") else ""
    if code_text:
        names = [label for label, _ in core]
        if "Code" in names:
            core[names.index("Code")] = ("Code", code_text)
        else:
            core.insert(1, ("Code", code_text))
    for i, (label, value) in enumerate(core):
        if label == "Code" and code.get("detail"):
            core[i] = (label, (value + " · " if value else "") + _text(code["detail"], "code.detail"))
        if label == "Dữ liệu" and data_spec.get("detail"):
            core[i] = (label, value + " · " + _text(data_spec["detail"], "data.detail"))

    def notes(field, pairs):
        out = []
        for i, entry in enumerate(_list(spec.get(field), field)):
            ew = "%s[%d]" % (field, i)
            _object(entry, ew)
            out.append({key: _text(entry.get(key), "%s.%s" % (ew, key)) for key in pairs})
        return out

    after = spec.get("stack_after") if isinstance(spec.get("stack_after"), dict) else {}
    return {
        "stack": {"name": stack.name, "dir": str(stack.dir), "description": getattr(stack, "description", "") or ""},
        "round": {"dir": round_dir, "name": os.path.basename(round_dir), "started": started, "ended": ended},
        "scope": scope,
        "command": _text(spec.get("command"), "command"),
        "gate": gate,
        "verdict": verdict,
        "counts": counts,
        "total": len(scenarios),
        "runs": runs,
        "stats": stats,
        "preexisting": {"items": [_text(v, "preexisting") for v in _list(spec.get("preexisting"), "preexisting")], "flagged": len([sc for sc in scenarios.values() if sc["analysis"].get("preexisting") is True])},
        "core": core,
        "dossier": [
            {"title": _text(group.get("title") or "Hồ sơ", "dossier[%d].title" % i), "rows": _rows(group.get("rows"), "dossier[%d].rows" % i)}
            for i, group in enumerate(_list(spec.get("dossier"), "dossier"))
            if _object(group, "dossier[%d]" % i)
        ],
        "pipeline": pipeline,
        "groups": groups,
        "badges": {str(k): _text(v, "badges") for k, v in badges.items()},
        "unknown_tags": unknown,
        "data": {"source": _text(_need(data_spec, "source", "data"), "data.source"), "recreated": _bool(_need(data_spec, "recreated", "data"), "data.recreated")},
        "notes": notes("notes", ("title", "text")),
        "residue": [_text(v, "residue") for v in _list(spec.get("residue"), "residue")],
        "stack_after": {"where": _text(after.get("where"), "stack_after.where"), "return": _text(after.get("return"), "stack_after.return")},
        "artifacts": _artifacts(round_dir),
        "redactions": redactions,
        "embed": embed,
    }


# ---------- lệnh ----------


def find_round(stack, target=""):
    """Thư mục vòng: đường dẫn, hoặc tên vòng dưới `e2e-results/` của stack. Bỏ trống: vòng mới nhất có round.json."""
    root = os.path.join(str(stack.dir), RESULTS)
    if target:
        if os.path.isdir(target):
            return os.path.abspath(target)
        if os.path.isdir(os.path.join(root, target)):
            return os.path.abspath(os.path.join(root, target))
        found = sorted(glob.glob(os.path.join(root, "*", "*", os.path.basename(target))))
        if len(found) == 1:
            return found[0]
        raise ToolError(
            "Tên vòng `%s` không duy nhất: %s" % (target, ", ".join(found)) if found else "Không thấy vòng `%s` dưới %s" % (target, root),
            2,
        )
    found = sorted((os.path.getmtime(os.path.join(d, ROUND_FILE)), d) for d in glob.glob(os.path.join(root, "*", "*", "round-*")) if os.path.isfile(os.path.join(d, ROUND_FILE)))
    if not found:
        raise ToolError("Chưa có vòng nào có `%s` dưới %s" % (ROUND_FILE, root), 3, hint="Ghi round.json vào thư mục của vòng, rồi chạy lại lệnh này.")
    return found[-1][1]


def run(stack, target="", do_open=False):
    """Dựng report.html của vòng, chép bản mới nhất vào e2e-results/latest/. Mã thoát 0 khi dựng được, bất kể vòng đạt hay không."""
    t0 = time.time()
    round_dir = find_round(stack, target)
    doing("Vòng: " + os.path.relpath(round_dir))
    model = build(stack, round_dir)
    for tag in model["unknown_tags"]:
        warn("Tag `%s` chưa có chú thích ở `badges` của round.json" % tag)
    for group in model["groups"]:
        for sc in group["cases"]:
            if sc["status"] in ("failed", "partial") and not sc["analysis"]:
                warn("`%s` không đạt nhưng `analysis` chưa có gì" % (sc["id"] or sc["title"]))
    report = os.path.join(round_dir, REPORT_FILE)
    with open(report, "w", encoding="utf-8") as f:
        f.write(view.render(model, round_dir))
    latest_dir = os.path.join(str(stack.dir), RESULTS, LATEST)
    os.makedirs(latest_dir, exist_ok=True)
    with open(os.path.join(latest_dir, REPORT_FILE), "w", encoding="utf-8") as f:
        f.write(view.render(model, latest_dir))
    emit()
    total, again = model["total"], len(model["runs"])
    summary = {
        "pass": "vòng đạt · %d/%d kịch bản đạt" % (total, total),
        "fail": "vòng chưa đạt · %d/%d kịch bản đạt cả %d lần" % (model["counts"]["full"], total, again) if again > 1 else "vòng chưa đạt · %d/%d kịch bản đạt" % (model["counts"]["full"], total),
        "blocked": "cổng chặn vòng · không kịch bản nào được chạy",
        "empty": "chưa có kịch bản nào được chạy",
    }[model["verdict"]]
    (ok if model["verdict"] == "pass" else bad)("report", "%s · %s" % (summary, since(t0)))
    item("Bản lưu:  %s" % report)
    item("Mới nhất: %s" % os.path.join(latest_dir, REPORT_FILE))
    emit("[e2e-html-report] kept: %s" % report)
    if do_open:
        _open(report)
    return 0


def _open(path):
    try:
        subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", path], check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        warn("Không mở được trình duyệt (%s). Mở tay: %s" % (e, path))
