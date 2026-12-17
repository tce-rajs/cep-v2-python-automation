"""Playwright-style UI Mode for CEP v2 Python Automation (test explorer, live runner, trace launcher)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

from utils.app_launcher import CLIENT_EXE, SETTINGS_PATH, _kill_stray_clients
from utils.report_builder import (
    LAST_RESULTS_FILE,
    REPORTS_DIR,
    _extract_short_reason,
    classify_failure,
    format_test_title,
    load_history,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CURRENT_TEST_FILE = REPORTS_DIR / ".current_test.json"
UI_STATUS_CACHE_FILE = REPORTS_DIR / ".ui_status_cache.json"
SESSION_RESULTS: dict[str, dict] = {}


def clear_session() -> None:
    SESSION_RESULTS.clear()
    try:
        CURRENT_TEST_FILE.write_text("{}", encoding="utf-8")
    except Exception:
        pass


def list_recent_runs(limit: int = 15) -> list[dict]:
    runs = []
    for h in reversed(load_history()[-limit:]):
        runs.append({
            "folder": h.get("folder", ""),
            "env": h.get("env", ""),
            "passed": h.get("passed", 0),
            "failed": h.get("failed", 0),
            "total": h.get("total", 0),
        })
    return runs


def _load_status_cache() -> dict[str, dict]:
    cache: dict[str, dict] = {}
    if UI_STATUS_CACHE_FILE.exists():
        try:
            cache = json.loads(UI_STATUS_CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    if not cache:
        for h in load_history():
            rj = REPORTS_DIR / h.get("folder", "") / "results.json"
            if rj.exists():
                try:
                    for r in json.loads(rj.read_text(encoding="utf-8")):
                        nid = r.get("nodeid", "")
                        if nid:
                            cache[nid] = r
                except Exception:
                    pass
    if LAST_RESULTS_FILE.exists():
        try:
            for r in json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8")):
                nid = r.get("nodeid", "")
                if nid:
                    cache[nid] = r
        except Exception:
            pass
    return cache


def _save_status_cache(cache: dict[str, dict]) -> None:
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        UI_STATUS_CACHE_FILE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except Exception:
        pass


class RunnerManager:
    """Manages a single background test-suite subprocess and streams its output."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = False
        self.proc: subprocess.Popen | None = None
        self.env = ""
        self.started_at = 0.0
        self.ended_at = 0.0
        self.exit_code: int | None = None
        self.expected_total = 0
        self.logs: list[str] = []
        self.last_report_url = ""
        self.last_evidence_url = ""

    def status_snapshot(self, since_line: int = 0) -> dict:
        with self._lock:
            live_results = []
            if LAST_RESULTS_FILE.exists():
                try:
                    live_results = json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8"))
                except Exception:
                    live_results = []
            if live_results:
                for r in live_results:
                    nid = r.get("nodeid", "")
                    if nid:
                        SESSION_RESULTS[nid] = r
                _save_status_cache(_load_status_cache())

            current_nodeid = ""
            current_steps = []
            if self.running and CURRENT_TEST_FILE.exists():
                try:
                    cur_data = json.loads(CURRENT_TEST_FILE.read_text(encoding="utf-8"))
                    current_nodeid = cur_data.get("nodeid", "")
                    current_steps = cur_data.get("steps", [])
                except Exception:
                    current_nodeid = ""
                    current_steps = []
            elapsed = (time.time() - self.started_at) if self.running else (
                (self.ended_at - self.started_at) if self.ended_at else 0.0
            )
            return {
                "running": self.running,
                "env": self.env,
                "elapsed_sec": round(elapsed, 1),
                "exit_code": self.exit_code,
                "expected_total": self.expected_total,
                "current_nodeid": current_nodeid,
                "current_steps": current_steps,
                "total_lines": len(self.logs),
                "lines": self.logs[since_line:],
                "live_results": live_results,
                "last_report_url": self.last_report_url,
                "last_evidence_url": self.last_evidence_url,
            }

    def start_run(
        self,
        env_name: str,
        targets: list[str] | None = None,
        keyword: str = "",
        failed_only: bool = False,
        long_timeouts: bool = False,
    ) -> tuple[bool, str]:
        with self._lock:
            if self.running:
                return False, "A test run is already in progress."

            cmd = [sys.executable, "-u", "run_suite.py", env_name]
            if failed_only:
                cmd.append("--failed")
            if targets:
                cmd.extend(targets)
            if keyword.strip():
                cmd.extend(["-k", keyword.strip()])

            run_env = os.environ.copy()
            run_env["PYTHONUNBUFFERED"] = "1"
            if long_timeouts:
                run_env["RUN_LONG_TIMEOUT_TESTS"] = "1"

            expected = 0
            try:
                all_items = discover_tests()
                if failed_only:
                    expected = sum(1 for r in SESSION_RESULTS.values() if r.get("status") == "failed")
                elif targets:
                    tset = set(targets)
                    expected = sum(1 for it in all_items if it["nodeid"] in tset or it["module"] in tset)
                else:
                    expected = len(all_items)
            except Exception:
                expected = 0

            self.running = True
            self.env = env_name
            self.started_at = time.time()
            self.ended_at = 0.0
            self.exit_code = None
            self.expected_total = expected
            self.logs = [f"$ {' '.join(cmd)}"]
            self.last_report_url = ""
            self.last_evidence_url = ""

            self.proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT_DIR),
                env=run_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )

        t = threading.Thread(target=self._reader_loop, daemon=True)
        t.start()
        return True, "Started"

    def _reader_loop(self) -> None:
        proc = self.proc
        if not proc or not proc.stdout:
            return
        try:
            for line in proc.stdout:
                clean = line.rstrip("\r\n")
                with self._lock:
                    self.logs.append(clean)
                    if len(self.logs) > 5000:
                        self.logs = self.logs[-4000:]
        finally:
            code = proc.wait()
            if LAST_RESULTS_FILE.exists():
                try:
                    for r in json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8")):
                        nid = r.get("nodeid", "")
                        if nid:
                            SESSION_RESULTS[nid] = r
                except Exception:
                    pass
            _save_status_cache(_load_status_cache())
            try:
                CURRENT_TEST_FILE.write_text("{}", encoding="utf-8")
            except Exception:
                pass
            history = load_history()
            latest = history[-1] if history else None
            with self._lock:
                self.running = False
                self.ended_at = time.time()
                self.exit_code = code
                self.proc = None
                if latest:
                    folder = latest.get("folder", "")
                    self.last_report_url = f"/{folder}/report.html"
                    if latest.get("has_evidence"):
                        self.last_evidence_url = f"/{folder}/evidence/index.html"
                self.logs.append(f"[Done] Exit code: {code}")

    def stop_run(self) -> bool:
        with self._lock:
            if not self.running or not self.proc:
                return False
            pid = self.proc.pid
            self.logs.append("[Stopped by user]")
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            else:
                self.proc.terminate()
        except Exception:
            pass
        _kill_stray_clients()
        try:
            CURRENT_TEST_FILE.write_text("{}", encoding="utf-8")
        except Exception:
            pass
        return True


RUNNER = RunnerManager()


def discover_tests(include_history: bool = False, run_folder: str = "") -> list[dict]:
    """Collect all pytest items and merge with current session or selected archived run."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-o", "addopts="],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    nodeids: list[str] = []
    for raw in proc.stdout.splitlines():
        line = raw.strip()
        if "::" in line and not line.startswith(("=", "-", "<")):
            nodeids.append(line)

    if run_folder:
        latest_map = {}
        rj = REPORTS_DIR / run_folder / "results.json"
        if rj.exists():
            try:
                for r in json.loads(rj.read_text(encoding="utf-8")):
                    nid = r.get("nodeid", "")
                    if nid:
                        latest_map[nid] = r
            except Exception:
                pass
        folders_to_scan = [run_folder]
    elif include_history:
        latest_map = _load_status_cache()
        folders_to_scan = [h.get("folder", "") for h in load_history()[-5:]]
    else:
        latest_map = dict(SESSION_RESULTS)
        folders_to_scan = [h.get("folder", "") for h in load_history()[-3:]]

    ev_map: dict[str, dict] = {}
    for folder in folders_to_scan:
        if not folder:
            continue
        ev_dir = REPORTS_DIR / folder / "evidence"
        if not ev_dir.exists():
            continue
        for d in ev_dir.iterdir():
            if d.is_dir() and (d / "evidence.json").exists():
                try:
                    ev = json.loads((d / "evidence.json").read_text(encoding="utf-8"))
                    nid = ev.get("nodeid", "")
                    if nid:
                        shot_name = "failure-moment.png" if (d / "failure-moment.png").exists() else "screenshot.png"
                        ev_map[nid] = {
                            "screenshot": f"/{folder}/evidence/{d.name}/{shot_name}" if (d / shot_name).exists() else "",
                            "trace_rel": f"reports/{folder}/evidence/{d.name}/trace.zip" if (d / "trace.zip").exists() else "",
                            "page_url": ev.get("page_url", ""),
                            "visible_text": ev.get("visible_text", ""),
                            "steps": ev.get("steps", []),
                            "console_logs": ev.get("console_logs", []),
                            "network_logs": ev.get("network_logs", []),
                            "console_errors": ev.get("console_errors", []),
                            "failed_requests": ev.get("failed_requests", []),
                        }
                except Exception:
                    pass

    items = []
    for nid in nodeids:
        parts = nid.split("::", 1)
        mod = parts[0]
        name = parts[1] if len(parts) > 1 else nid
        res = latest_map.get(nid, {})
        ev = ev_map.get(nid, {})
        tc_id, tc_title = format_test_title(name)
        status = res.get("status", "unrun")
        items.append(
            {
                "nodeid": nid,
                "module": mod,
                "name": name,
                "tc_id": tc_id,
                "tc_title": tc_title,
                "display_name": f"{tc_id}: {tc_title}" if tc_id else tc_title,
                "status": status,
                "duration": res.get("duration", 0.0),
                "error": res.get("error", ""),
                "reason": _extract_short_reason(res.get("error", "")) if status == "failed" else "",
                "category": classify_failure(
                    res.get("error", ""),
                    ev.get("failed_requests"),
                    ev.get("console_errors"),
                ) if status == "failed" else "",
                "screenshot": ev.get("screenshot", ""),
                "trace_rel": ev.get("trace_rel", ""),
                "page_url": ev.get("page_url", ""),
                "visible_text": ev.get("visible_text", ""),
                "steps": res.get("steps") or ev.get("steps") or [],
                "console_logs": res.get("console_logs") or ev.get("console_logs") or [],
                "network_logs": res.get("network_logs") or ev.get("network_logs") or [],
                "console_errors": res.get("console_errors") or ev.get("console_errors") or [],
                "failed_requests": res.get("failed_requests") or ev.get("failed_requests") or [],
            }
        )
    return items


def launch_trace_viewer(trace_rel: str) -> tuple[bool, str]:
    target = (ROOT_DIR / trace_rel).resolve()
    if not str(target).startswith(str(REPORTS_DIR.resolve())) or not target.exists():
        return False, "Trace file not found."
    playwright_exe = Path(sys.executable).parent / ("playwright.exe" if os.name == "nt" else "playwright")
    cmd = [str(playwright_exe) if playwright_exe.exists() else "playwright", "show-trace", str(target)]
    subprocess.Popen(cmd, cwd=str(ROOT_DIR))
    return True, "Launched trace viewer"


def diagnose_environment() -> list[dict]:
    """Run quick checks on desktop app, settings, .env, and Playwright for troubleshooting."""
    checks = [
        {"name": "Desktop App (Tata ClassEdge School.exe)", "ok": CLIENT_EXE.exists(), "detail": str(CLIENT_EXE)},
    ]
    settings_ok = SETTINGS_PATH.exists()
    settings_detail = str(SETTINGS_PATH)
    if settings_ok:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            profiles = data.get("profiles") or []
            settings_detail = f"{len(profiles)} profile(s): " + ", ".join(p.get("path", "") for p in profiles)
        except Exception as exc:
            settings_ok = False
            settings_detail = f"Invalid JSON: {exc}"
    checks.append({"name": "Client Settings (tce_settings.json)", "ok": settings_ok, "detail": settings_detail})

    env_file = ROOT_DIR / ".env"
    env_url = "Missing .env"
    env_ok = env_file.exists()
    if env_ok:
        for ln in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.startswith("BASE_URL="):
                env_url = ln.split("=", 1)[1].strip()
                break
    checks.append({"name": "Active .env BASE_URL", "ok": env_ok, "detail": env_url})

    pw_exe = Path(sys.executable).parent / ("playwright.exe" if os.name == "nt" else "playwright")
    checks.append({"name": "Playwright CLI", "ok": pw_exe.exists(), "detail": str(pw_exe)})
    return checks


def render_ui_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>CEP v2 Test Runner</title>
  <style>
    * { box-sizing: border-box; }
    html, body { height: 100%; margin: 0; }
    body {
      --bg: #f6f8fa; --surface: #ffffff; --surface-2: #f1f3f5; --text: #1f2328;
      --muted: #656d76; --line: #d0d7de; --accent: #0969da; --accent-fg: #ffffff;
      --ok: #1a7f37; --ok-bg: #dafbe1; --bad: #cf222e; --bad-bg: #ffebe9;
      --warn: #9a6700; --warn-bg: #fff8c5;
      display: flex; flex-direction: column;
      background: var(--bg); color: var(--text); font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    body[data-theme="dark"] {
      --bg: #0d1117; --surface: #161b22; --surface-2: #21262d; --text: #e6edf3;
      --muted: #8b949e; --line: #30363d; --accent: #58a6ff; --accent-fg: #0d1117;
      --ok: #3fb950; --ok-bg: rgba(46,160,67,.18); --bad: #f85149; --bad-bg: rgba(248,81,73,.18);
      --warn: #d29922; --warn-bg: rgba(187,128,9,.18);
    }
    code, pre { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
    .conn-banner { padding: 6px 14px; background: var(--bad-bg); color: var(--bad); font-weight: 600; font-size: 12px; border-bottom: 1px solid var(--line); }
    .topbar {
      display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
      padding: 8px 14px; background: var(--surface); border-bottom: 1px solid var(--line);
    }
    .brand { font-size: 16px; font-weight: 600; margin-right: 6px; }
    select, input[type="search"], button {
      height: 34px; border: 1px solid var(--line); border-radius: 6px;
      background: var(--surface); color: var(--text); padding: 0 11px; font-size: 13px;
    }
    button { cursor: pointer; font-weight: 500; }
    button:hover:not(:disabled) { background: var(--surface-2); }
    button:disabled { opacity: 0.45; cursor: not-allowed; }
    .btn-primary { background: var(--accent); border-color: var(--accent); color: var(--accent-fg); }
    .btn-primary:hover:not(:disabled) { filter: brightness(1.06); background: var(--accent); }
    .btn-danger { background: var(--bad); border-color: var(--bad); color: #fff; }
    .btn-danger:hover:not(:disabled) { filter: brightness(1.06); background: var(--bad); }
    .spacer { flex: 1; }
    .link-btn { text-decoration: none; color: var(--accent); font-weight: 500; font-size: 13px; padding: 4px 8px; }
    .link-btn:hover { text-decoration: underline; }
    .workspace { display: flex; flex: 1; min-height: 0; }
    .sidebar {
      width: 450px; min-width: 300px; border-right: 1px solid var(--line);
      background: var(--surface); display: flex; flex-direction: column; min-height: 0;
    }
    .side-top { padding: 10px; border-bottom: 1px solid var(--line); display: grid; gap: 8px; }
    .row { display: flex; gap: 6px; align-items: center; }
    .row input[type="search"] { flex: 1; }
    .tabs-filter { display: flex; gap: 4px; flex-wrap: wrap; }
    .ftab { height: 28px; padding: 0 10px; font-size: 12px; border-radius: 14px; background: var(--surface-2); border: 1px solid transparent; }
    .ftab.active { background: var(--accent); color: var(--accent-fg); }
    .tree { flex: 1; overflow: auto; padding: 6px 8px 24px; }
    .mod-group { margin-bottom: 6px; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
    .mod-head {
      display: flex; align-items: center; gap: 6px; padding: 8px 10px;
      background: var(--surface-2); font-weight: 600; font-size: 13px; cursor: pointer;
    }
    .mod-head code { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .mod-cnt { color: var(--muted); font-size: 12px; font-weight: 500; }
    .run-ico { height: 24px; padding: 0 8px; font-size: 12px; }
    .test-row {
      display: flex; align-items: center; gap: 7px; padding: 7px 10px;
      border-top: 1px solid var(--line); cursor: pointer; font-size: 13px;
    }
    .test-row:hover { background: var(--surface-2); }
    .test-row.selected { background: var(--surface-2); box-shadow: inset 3px 0 0 var(--accent); }
    .test-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .st-pill { font-size: 11px; font-weight: 700; padding: 2px 7px; border-radius: 4px; flex: 0 0 auto; }
    .st-pill.passed { background: var(--ok-bg); color: var(--ok); }
    .st-pill.failed { background: var(--bad-bg); color: var(--bad); }
    .st-pill.skipped, .st-pill.xfail, .st-pill.blocked { background: var(--warn-bg); color: var(--warn); }
    .st-pill.running { background: var(--warn-bg); color: var(--warn); }
    .st-pill.queued, .st-pill.unrun { background: var(--surface-2); color: var(--muted); }
    .dur { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
    .main { flex: 1; display: flex; flex-direction: column; min-width: 0; min-height: 0; }
    .status-bar {
      display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
      padding: 9px 14px; background: var(--surface); border-bottom: 1px solid var(--line); font-size: 13px;
    }
    .prog-wrap { height: 2px; background: var(--line); width: 100%; }
    .prog-fill { height: 100%; width: 0%; background: var(--accent); transition: width 200ms ease; }
    .tabs { display: flex; gap: 2px; padding: 8px 14px 0; background: var(--surface); border-bottom: 1px solid var(--line); }
    .tab { border: 1px solid transparent; border-bottom: 0; border-radius: 6px 6px 0 0; background: transparent; padding: 7px 14px; height: auto; font-size: 13px; }
    .tab.active { background: var(--bg); border-color: var(--line); font-weight: 600; }
    .panel { flex: 1; overflow: auto; padding: 14px; display: none; }
    .panel.active { display: block; }
    .console-box {
      margin: 0; padding: 12px; border-radius: 6px; border: 1px solid var(--line);
      background: #0d1117; color: #e6edf3; font: 13px/1.55 ui-monospace, SFMono-Regular, Consolas, monospace;
      min-height: calc(100% - 36px); overflow: auto; white-space: pre-wrap; word-break: break-word;
    }
    .ln-pass { color: #3fb950; }
    .ln-fail { color: #f85149; background: rgba(248,81,73,.09); border-left: 2px solid #f85149; padding-left: 6px; }
    .ln-skip { color: #d29922; }
    .ln-step { color: #58a6ff; }
    .ln-head { color: #e6edf3; font-weight: 700; margin-top: 4px; }
    .ln-file { color: #79c0ff; }
    .ln-dim { color: #6e7681; }
    .ln-warn { color: #d29922; }
    .fail-console {
      margin: 6px 0 12px; padding: 12px; border-radius: 6px; border: 1px solid var(--line);
      background: #0d1117; color: #e6edf3; font: 13px/1.55 ui-monospace, SFMono-Regular, Consolas, monospace;
      max-height: 360px; overflow: auto; white-space: pre-wrap; word-break: break-word;
    }
    .insp-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(280px, 1fr); gap: 16px; align-items: start; }
    .insp-side { position: sticky; top: 0; }
    @media (max-width: 980px) { .insp-grid { grid-template-columns: 1fr; } .insp-side { position: static; } }
    .card { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 16px; }
    .insp-shot { max-width: 100%; max-height: 420px; border: 1px solid var(--line); border-radius: 6px; margin: 10px 0; cursor: zoom-in; }
    pre.err { background: var(--surface-2); border: 1px solid var(--line); padding: 10px; border-radius: 6px; overflow: auto; font-size: 13px; white-space: pre-wrap; }
    .err-box { padding: 12px 14px; border: 1px solid var(--line); border-radius: 6px; background: var(--bad-bg); margin: 10px 0; }
    .pass-box { padding: 12px 14px; border: 1px solid var(--line); border-radius: 6px; background: var(--ok-bg); color: var(--ok); margin: 10px 0; font-weight: 600; }
    label.chk { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; color: var(--muted); cursor: pointer; }
  </style>
</head>
<body>
  <div id="connBanner" class="conn-banner" hidden>Server disconnected — restart OPEN-UI.cmd to reconnect.</div>
  <header class="topbar">
    <span class="brand">CEP v2 Test Runner</span>
    <select id="envSelect" title="Target Server">
      <option value="qa">QA</option>
      <option value="ultra">ULTRA</option>
      <option value="localhost">Localhost</option>
    </select>
    <button id="runAllBtn" class="btn-primary">▶ Run All</button>
    <button id="runVisBtn" title="Run all currently visible tests">▶ Run Visible</button>
    <button id="runSelBtn" disabled>▶ Run Selected (0)</button>
    <button id="rerunBtn">↻ Rerun Failed</button>
    <button id="stopBtn" class="btn-danger" disabled>■ Stop</button>
    <label class="chk"><input type="checkbox" id="longChk" /> 4-min tests</label>
    <span class="spacer"></span>
    <select id="runHistorySelect" title="Switch session or archived run" style="max-width:210px">
      <option value="">Current Session</option>
    </select>
    <button id="clearSessBtn" title="Reset session statuses">Clear</button>
    <button id="diagBtn">Setup Check</button>
    <a class="link-btn" href="/index.html" target="_blank">Reports ↗</a>
    <button id="themeBtn">Dark</button>
  </header>

  <div class="workspace">
    <aside class="sidebar">
      <div class="side-top">
        <div class="row">
          <input type="search" id="searchTests" placeholder="Search tests (Ctrl+F)..." />
          <button id="refreshBtn" title="Reload test list">↻</button>
        </div>
        <div class="tabs-filter" id="statusChips">
          <button type="button" class="ftab active" data-st="all">All</button>
          <button type="button" class="ftab" data-st="passed">Passed</button>
          <button type="button" class="ftab" data-st="failed">Failed</button>
          <button type="button" class="ftab" data-st="skipped">Skipped</button>
        </div>
        <div class="row" style="justify-content:space-between">
          <span id="treeCount" style="color:var(--muted);font-size:12px">Loading...</span>
          <div style="display:flex;gap:4px">
            <button id="selFailBtn" style="height:24px;font-size:11px">Select Failed</button>
            <button id="expandAllBtn" style="height:24px;font-size:11px">Expand</button>
            <button id="collapseAllBtn" style="height:24px;font-size:11px">Collapse</button>
            <button id="clearSelBtn" style="height:24px;font-size:11px">Uncheck</button>
          </div>
        </div>
      </div>
      <div class="tree" id="tree"></div>
    </aside>

    <main class="main">
      <div class="status-bar">
        <span id="runState" style="font-weight:600">Ready</span>
        <span id="elapsedTxt" style="color:var(--muted)">0.0s</span>
        <span id="progTxt" style="font-weight:600"></span>
        <span id="liveCounts" style="color:var(--muted)"></span>
        <span id="currentTestTxt" style="color:var(--muted)"></span>
        <span class="spacer"></span>
        <span id="resultLinks"></span>
      </div>
      <div class="prog-wrap"><div class="prog-fill" id="progFill"></div></div>
      <div class="tabs">
        <button class="tab active" data-tab="stepsPanel" id="stepsTabBtn">Steps</button>
        <button class="tab" data-tab="consolePanel">Output</button>
        <button class="tab" data-tab="inspectPanel">Failure &amp; Trace</button>
        <button class="tab" data-tab="netPanel" id="netTabBtn">Console &amp; Network</button>
      </div>
      <section id="stepsPanel" class="panel active">
        <div id="stepsBody" class="card">Run any test (or click a test on the left) to see the exact steps executing in real time.</div>
      </section>
      <section id="consolePanel" class="panel">
        <div style="display:flex;gap:6px;justify-content:space-between;align-items:center;flex-wrap:wrap;margin-bottom:6px;">
          <div style="display:flex;gap:4px;align-items:center;">
            <button type="button" class="ftab active cfilter" data-cf="all">All</button>
            <button type="button" class="ftab cfilter" data-cf="fail">Failures</button>
            <button type="button" class="ftab cfilter" data-cf="step">Steps</button>
            <input type="search" id="logSearch" placeholder="Filter output..." style="height:24px;width:170px;font-size:11px" />
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <label class="chk"><input type="checkbox" id="autoScrollChk" checked /> Auto-scroll</label>
            <button type="button" style="height:24px;font-size:11px" onclick="navigator.clipboard.writeText(document.getElementById('consoleOut').innerText)">Copy Log</button>
            <button type="button" style="height:24px;font-size:11px" onclick="document.getElementById('consoleOut').innerHTML=''">Clear</button>
          </div>
        </div>
        <div class="console-box" id="consoleOut">Ready. Pick a server and click ▶ on any test, module, or "Run All".</div>
      </section>
      <section id="inspectPanel" class="panel">
        <div id="inspectBody" class="card">Click any test on the left (or use ↑ / ↓ + Enter) to see its status, screenshot, error details, or open Playwright Trace.</div>
      </section>
      <section id="netPanel" class="panel">
        <div id="netBody" class="card">Select a test on the left to view Console Errors and Failed Network Requests.</div>
      </section>
    </main>
  </div>

  <dialog id="shotDlg" style="max-width:95vw;max-height:95vh;padding:8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);" onclick="this.close()">
    <img id="shotBig" style="max-width:92vw;max-height:88vh;display:block;" alt="Screenshot" />
  </dialog>

  <dialog id="diagDlg" style="width:min(600px,92vw);border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--text);padding:16px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
      <strong>Setup Check</strong>
      <button type="button" onclick="document.getElementById('diagDlg').close()">Close</button>
    </div>
    <div id="diagBody">Checking...</div>
  </dialog>

  <script>
    const themeBtn = document.getElementById('themeBtn');
    const envSelect = document.getElementById('envSelect');
    const autoScrollChk = document.getElementById('autoScrollChk');
    const runHistorySelect = document.getElementById('runHistorySelect');

    let isDark = localStorage.getItem('reportDarkMode') === 'true' || (localStorage.getItem('reportDarkMode') === null && window.matchMedia('(prefers-color-scheme: dark)').matches);
    function applyTheme(dark) {
      document.body.dataset.theme = dark ? 'dark' : 'light';
      themeBtn.textContent = dark ? 'Light' : 'Dark';
      localStorage.setItem('reportDarkMode', dark ? 'true' : 'false');
    }
    applyTheme(isDark);
    themeBtn.addEventListener('click', () => applyTheme(document.body.dataset.theme !== 'dark'));

    try {
      const savedEnv = localStorage.getItem('uiModeEnv');
      if (savedEnv) envSelect.value = savedEnv;
      const savedAuto = localStorage.getItem('uiModeAutoScroll');
      if (savedAuto !== null) autoScrollChk.checked = savedAuto === 'true';
    } catch {}
    envSelect.addEventListener('change', () => { try { localStorage.setItem('uiModeEnv', envSelect.value); } catch {} });
    autoScrollChk.addEventListener('change', () => { try { localStorage.setItem('uiModeAutoScroll', autoScrollChk.checked ? 'true' : 'false'); } catch {} });

    let COLLAPSED = new Set();
    try { COLLAPSED = new Set(JSON.parse(localStorage.getItem('uiModeCollapsed') || '[]')); } catch {}
    function saveCollapsed() { try { localStorage.setItem('uiModeCollapsed', JSON.stringify(Array.from(COLLAPSED))); } catch {} }

    let ALL_TESTS = [];
    const SELECTED = new Set();
    let ACTIVE_NODEID = '';
    let ACTIVE_STATUS = localStorage.getItem('uiModeFilter') || 'all';
    let CURRENT_NODEID = '';
    let LOG_CURSOR = 0;
    let POLL_TIMER = null;
    let WAS_RUNNING = false;

    function esc(s) { return String(s || '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
    function statusLabel(st) {
      if (st === 'running') return 'RUN';
      if (st === 'passed') return 'PASS';
      if (st === 'failed') return 'FAIL';
      if (st === 'skipped') return 'SKIP';
      if (st === 'blocked') return 'BLK';
      if (st === 'xfail') return 'XFAIL';
      if (st === 'queued') return 'WAIT';
      return '—';
    }

    let LOG_FILTER = 'all';
    function classifyLogLine(ln) {
      if (/\\bPASSED\\b/.test(ln)) return 'ln-pass';
      if (/^E\\s+|\\b(FAILED|ERROR)\\b|Error:|Exception:/.test(ln)) return 'ln-fail';
      if (/\\b(SKIPPED|XFAIL)\\b/.test(ln) || /^\\s*-\\s+waiting for|^\\s*Call log:/.test(ln)) return 'ln-skip';
      if (ln.startsWith('[STEP]') || ln.startsWith('$ ')) return 'ln-step';
      if (/^[=_]{4,}/.test(ln)) return 'ln-head';
      if (/\\.venv\\\\/.test(ln)) return 'ln-dim';
      if (/^(tests|pages|utils|config|conftest)[\\\\/]/.test(ln)) return 'ln-file';
      return '';
    }
    function applyConsoleFilter() {
      const q = (document.getElementById('logSearch').value || '').trim().toLowerCase();
      document.querySelectorAll('#consoleOut > div').forEach(d => {
        const cls = d.className || '';
        const okType = LOG_FILTER === 'all' || (LOG_FILTER === 'fail' && cls === 'ln-fail') || (LOG_FILTER === 'step' && cls === 'ln-step');
        const okQ = !q || d.textContent.toLowerCase().includes(q);
        d.hidden = !(okType && okQ);
      });
    }
    function appendLogLines(lines) {
      const el = document.getElementById('consoleOut');
      const frag = document.createDocumentFragment();
      const q = (document.getElementById('logSearch').value || '').trim().toLowerCase();
      for (const ln of lines) {
        const div = document.createElement('div');
        const cls = classifyLogLine(ln);
        if (cls) div.className = cls;
        div.textContent = ln;
        const okType = LOG_FILTER === 'all' || (LOG_FILTER === 'fail' && cls === 'ln-fail') || (LOG_FILTER === 'step' && cls === 'ln-step');
        const okQ = !q || ln.toLowerCase().includes(q);
        div.hidden = !(okType && okQ);
        frag.appendChild(div);
      }
      el.appendChild(frag);
      if (autoScrollChk.checked) el.scrollTop = el.scrollHeight;
    }
    function renderFormattedTraceback(errText) {
      return String(errText || '').split('\\n').map(ln => {
        const cls = classifyLogLine(ln);
        return '<div class="' + cls + '">' + esc(ln) + '</div>';
      }).join('');
    }

    async function loadTests() {
      const runVal = runHistorySelect.value;
      const url = runVal ? ('/api/tests?run=' + encodeURIComponent(runVal)) : '/api/tests';
      const res = await fetch(url);
      const data = await res.json();
      ALL_TESTS = data.tests || [];
      if (data.runs && runHistorySelect.options.length <= 1) {
        for (const r of data.runs) {
          const opt = document.createElement('option');
          opt.value = r.folder;
          opt.textContent = r.folder + ' (' + r.env.toUpperCase() + ' · ' + r.passed + '/' + r.total + ')';
          runHistorySelect.appendChild(opt);
        }
      }
      renderTree();
      if (ACTIVE_NODEID) showInspector(ACTIVE_NODEID);
    }

    function updateChips() {
      const counts = { all: ALL_TESTS.length, passed: 0, failed: 0, skipped: 0 };
      ALL_TESTS.forEach(t => { if (counts[t.status] !== undefined) counts[t.status]++; });
      document.querySelectorAll('#statusChips .ftab').forEach(c => {
        const k = c.dataset.st;
        const lbl = k.charAt(0).toUpperCase() + k.slice(1);
        c.textContent = lbl + ' (' + (counts[k] ?? 0) + ')';
        c.classList.toggle('active', k === ACTIVE_STATUS);
      });
    }

    function getVisibleTests() {
      const q = document.getElementById('searchTests').value.trim().toLowerCase();
      return ALL_TESTS.filter(t => {
        if (ACTIVE_STATUS !== 'all' && t.status !== ACTIVE_STATUS) return false;
        const hay = (t.nodeid + ' ' + (t.display_name || '')).toLowerCase();
        return !q || hay.includes(q);
      });
    }

    function patchRowInPlace(t) {
      const row = document.querySelector('.test-row[data-nodeid="' + CSS.escape(t.nodeid) + '"]');
      if (!row) return false;
      const effStatus = (CURRENT_NODEID && t.nodeid === CURRENT_NODEID) ? 'running' : t.status;
      const pill = row.querySelector('.st-pill');
      if (pill) { pill.className = 'st-pill ' + effStatus; pill.textContent = statusLabel(effStatus); }
      const dur = row.querySelector('.dur');
      if (dur) dur.textContent = t.duration ? (t.duration + 's') : '';
      return true;
    }

    function renderTree() {
      updateChips();
      const vis = getVisibleTests();
      const byMod = new Map();
      for (const t of vis) {
        if (!byMod.has(t.module)) byMod.set(t.module, []);
        byMod.get(t.module).push(t);
      }
      document.getElementById('treeCount').textContent = vis.length + ' / ' + ALL_TESTS.length + ' tests';
      const tree = document.getElementById('tree');
      tree.innerHTML = '';
      for (const [mod, tests] of byMod.entries()) {
        const grp = document.createElement('div');
        grp.className = 'mod-group';
        const passes = tests.filter(x => x.status === 'passed').length;
        const fails = tests.filter(x => x.status === 'failed').length;
        const head = document.createElement('div');
        head.className = 'mod-head';
        head.innerHTML = '<code>' + esc(mod) + '</code>' +
          '<span class="mod-cnt">' + passes + '/' + tests.length + (fails ? ' · ' + fails + ' fail' : '') + '</span>' +
          '<button type="button" class="run-ico" title="Run module">▶</button>';
        const body = document.createElement('div');
        body.className = 'mod-body';
        body.hidden = COLLAPSED.has(mod);
        head.querySelector('.run-ico').addEventListener('click', (e) => { e.stopPropagation(); startRun([mod], false); });
        head.addEventListener('click', () => {
          body.hidden = !body.hidden;
          if (body.hidden) COLLAPSED.add(mod); else COLLAPSED.delete(mod);
          saveCollapsed();
        });

        for (const t of tests) {
          const effStatus = (CURRENT_NODEID && t.nodeid === CURRENT_NODEID) ? 'running' : t.status;
          const row = document.createElement('div');
          row.className = 'test-row' + (t.nodeid === ACTIVE_NODEID ? ' selected' : '');
          row.dataset.nodeid = t.nodeid;
          row.innerHTML = '<input type="checkbox" class="t-chk" ' + (SELECTED.has(t.nodeid) ? 'checked' : '') + ' />' +
            '<span class="st-pill ' + esc(effStatus) + '">' + statusLabel(effStatus) + '</span>' +
            '<span class="test-name" title="' + esc(t.display_name || t.name) + '">' +
            (t.tc_id ? '<strong>' + esc(t.tc_id) + '</strong> ' : '') + esc(t.tc_title || t.name) + '</span>' +
            '<span class="dur">' + (t.duration ? (t.duration + 's') : '') + '</span>' +
            '<button type="button" class="run-ico" title="Run test">▶</button>';
          row.querySelector('.t-chk').addEventListener('click', (e) => {
            e.stopPropagation();
            if (e.target.checked) SELECTED.add(t.nodeid); else SELECTED.delete(t.nodeid);
            updateSelBtn();
          });
          row.querySelector('.run-ico').addEventListener('click', (e) => { e.stopPropagation(); startRun([t.nodeid], false); });
          row.addEventListener('click', () => selectTest(t.nodeid, true));
          body.appendChild(row);
        }
        grp.appendChild(head);
        grp.appendChild(body);
        tree.appendChild(grp);
      }
      updateSelBtn();
    }

    function selectTest(nodeid, openTab) {
      ACTIVE_NODEID = nodeid;
      document.querySelectorAll('.test-row.selected').forEach(x => x.classList.remove('selected'));
      const row = document.querySelector('.test-row[data-nodeid="' + CSS.escape(nodeid) + '"]');
      if (row) { row.classList.add('selected'); row.scrollIntoView({ block: 'nearest' }); }
      showInspector(nodeid);
      if (openTab) switchTab('inspectPanel');
    }

    function updateSelBtn() {
      const n = SELECTED.size;
      const b = document.getElementById('runSelBtn');
      b.textContent = '▶ Run Selected (' + n + ')';
      b.disabled = n === 0 || !document.getElementById('stopBtn').disabled;
    }

    function switchTab(id) {
      document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === id));
      document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.id === id));
    }
    document.querySelectorAll('.tab').forEach(t => t.addEventListener('click', () => switchTab(t.dataset.tab)));

    function stepFail(dir) {
      const fails = ALL_TESTS.filter(x => x.status === 'failed');
      if (!fails.length) return;
      const idx = fails.findIndex(x => x.nodeid === ACTIVE_NODEID);
      const next = fails[(idx + dir + fails.length) % fails.length];
      selectTest(next.nodeid, true);
    }

    function showInspector(nodeid) {
      const t = ALL_TESTS.find(x => x.nodeid === nodeid);
      if (!t) return;
      const fails = ALL_TESTS.filter(x => x.status === 'failed');
      let out = '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">' +
        '<h3 style="margin:0">' + esc(t.display_name || t.name) + '</h3>';
      if (fails.length) {
        out += '<div style="display:flex;gap:6px"><button type="button" onclick="stepFail(-1)">← Prev Fail</button><button type="button" onclick="stepFail(1)">Next Fail →</button></div>';
      }
      out += '</div>';
      out += '<p style="color:var(--muted);margin:6px 0 12px"><code>' + esc(t.nodeid) + '</code> · <span class="st-pill ' + esc(t.status) + '">' + statusLabel(t.status) + '</span> · ' + t.duration + 's</p>';
      out += '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px"><button type="button" class="btn-primary" onclick="startRun([\\'' + esc(t.nodeid) + '\\'], false)">▶ Run This Test</button>';
      if (t.trace_rel) {
        out += '<button type="button" onclick="fetch(\\'/api/open-trace\\',{method:\\'POST\\',headers:{\\'Content-Type\\':\\'application/json\\'},body:JSON.stringify({trace_rel:\\'' + esc(t.trace_rel) + '\\'})})">Open Playwright Trace</button>';
      }
      out += '</div>';
      if (t.status === 'passed') {
        out += '<div class="pass-box">✓ Passed in ' + t.duration + 's</div>';
      }
      let leftCol = '';
      if (t.reason) {
        leftCol += '<div class="err-box"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">' +
          '<strong style="color:var(--bad)">Why it failed · ' + esc(t.category || 'Failure') + '</strong>' +
          '<button type="button" style="height:24px;font-size:11px" onclick="navigator.clipboard.writeText(ALL_TESTS.find(x=>x.nodeid===\\'' + esc(t.nodeid) + '\\').error || \\'\\')">Copy Error</button>' +
          '</div><div>' + esc(t.reason) + '</div></div>';
      }
      if (t.steps && t.steps.length) {
        leftCol += '<h4>Test Steps Executed</h4><ol style="margin:6px 0 12px;padding-left:20px;line-height:1.6">';
        t.steps.forEach((st, i) => {
          const isFailStep = t.status === 'failed' && i === t.steps.length - 1;
          const dtTxt = (st.dt !== undefined) ? (' +' + st.dt + 's') : '';
          leftCol += '<li style="color:' + (isFailStep ? 'var(--bad);font-weight:600' : 'var(--text)') + '">' +
            esc(st.label) + ' <span style="color:var(--muted);font-size:11px">(' + esc(st.at || '') + dtTxt + ')</span>' +
            (isFailStep ? ' ✗' : ' ✓') + '</li>';
        });
        leftCol += '</ol>';
      }
      if (t.error) leftCol += '<h4>Failure Console (Traceback)</h4><div class="fail-console">' + renderFormattedTraceback(t.error) + '</div>';
      if (t.page_url) leftCol += '<p style="color:var(--muted)"><strong>Page URL:</strong> <code>' + esc(t.page_url) + '</code></p>';
      if (t.visible_text) leftCol += '<details><summary style="cursor:pointer;font-weight:600">Visible Page Text</summary><pre class="err">' + esc(t.visible_text) + '</pre></details>';

      let rightCol = '';
      if (t.screenshot) {
        rightCol += '<div style="font-weight:600;margin-bottom:6px">Failure Screenshot (click to zoom)</div>' +
          '<img class="insp-shot" style="margin-top:0" onclick="document.getElementById(\\'shotBig\\').src=this.src;document.getElementById(\\'shotDlg\\').showModal();" src="' + esc(t.screenshot) + '" alt="Failure screenshot" title="Click to zoom" />';
      }
      if (rightCol && leftCol) {
        out += '<div class="insp-grid"><div>' + leftCol + '</div><div class="insp-side">' + rightCol + '</div></div>';
      } else {
        out += leftCol + rightCol;
      }
      document.getElementById('inspectBody').innerHTML = out;

      const stepsHtml = renderStepsList(t.steps || [], t.status === 'failed');
      document.getElementById('stepsTabBtn').textContent = 'Steps' + ((t.steps && t.steps.length) ? ' (' + t.steps.length + ')' : '');
      document.getElementById('stepsBody').innerHTML =
        '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">' +
        '<div><strong>' + esc(t.display_name || t.name) + '</strong> <span class="st-pill ' + esc(t.status) + '">' + statusLabel(t.status) + '</span></div>' +
        '<button type="button" class="btn-primary" onclick="startRun([\\'' + esc(t.nodeid) + '\\'], false)">▶ Run This Test</button></div>' +
        (stepsHtml || '<div style="color:var(--muted)">No steps recorded for this test yet. Click <strong>▶ Run This Test</strong> to watch steps execute live.</div>');

      const cl = t.console_logs || [];
      const ce = t.console_errors || [];
      const nl = t.network_logs || [];
      const fr = t.failed_requests || [];
      const conItems = cl.length ? cl : ce.map(e => '[ERROR] ' + e);
      const netCount = nl.length || fr.length;
      document.getElementById('netTabBtn').textContent = 'Console & Network (' + (conItems.length + netCount) + ')';

      let conHtml = '<h4>Browser Console (' + conItems.length + ')</h4>';
      if (conItems.length) {
        conHtml += '<div class="fail-console" style="max-height:220px">' + conItems.map(ln => {
          const c = /^\\[(ERROR|PAGEERROR)\\]/.test(ln) ? 'ln-fail' : (/^\\[WARN/.test(ln) ? 'ln-skip' : '');
          return '<div class="' + c + '">' + esc(ln) + '</div>';
        }).join('') + '</div>';
      } else {
        conHtml += '<p style="color:var(--muted)">No browser console messages recorded.</p>';
      }

      let netHtml = '<h4>Network Requests (' + netCount + ')</h4>';
      if (nl.length) {
        netHtml += '<div style="max-height:300px;overflow:auto;border:1px solid var(--line);border-radius:6px"><table style="width:100%;border-collapse:collapse;font-size:12px"><thead><tr style="background:var(--surface-2);text-align:left"><th style="padding:6px 8px">Status</th><th style="padding:6px 8px">Method</th><th style="padding:6px 8px">Type</th><th style="padding:6px 8px">URL</th></tr></thead><tbody>' +
          nl.map(r => {
            const bad = !r.status || r.status >= 400;
            return '<tr style="border-top:1px solid var(--line)"><td style="padding:5px 8px"><span class="st-pill ' + (bad ? 'failed' : 'passed') + '">' + (r.status || 'ERR') + '</span></td>' +
              '<td style="padding:5px 8px"><code>' + esc(r.method) + '</code></td>' +
              '<td style="padding:5px 8px;color:var(--muted)">' + esc(r.type || '') + '</td>' +
              '<td style="padding:5px 8px;word-break:break-all"><code>' + esc(r.url) + '</code></td></tr>';
          }).join('') + '</tbody></table></div>';
      } else if (fr.length) {
        netHtml += '<div class="fail-console">' + fr.map(x => '<div class="ln-fail">' + esc(x) + '</div>').join('') + '</div>';
      } else {
        netHtml += '<p style="color:var(--muted)">No network requests recorded.</p>';
      }

      document.getElementById('netBody').innerHTML =
        '<h3 style="margin-top:0">' + esc(t.display_name || t.name) + '</h3>' + conHtml + netHtml;
    }

    function renderStepsList(steps, isFailed, isRunning) {
      if (!steps || !steps.length) return '';
      let h = '<ol style="margin:6px 0 12px;padding-left:22px;line-height:1.7">';
      steps.forEach((st, i) => {
        const isLast = i === steps.length - 1;
        const dtTxt = (st.dt !== undefined) ? (' +' + st.dt + 's') : '';
        let badge = ' <span style="color:var(--ok)">✓</span>';
        let style = 'color:var(--text)';
        if (isRunning && isLast) {
          badge = ' <span style="color:var(--warn)">⏳</span>';
          style = 'color:var(--warn);font-weight:600';
        } else if (isFailed && isLast) {
          badge = ' <span style="color:var(--bad)">✗</span>';
          style = 'color:var(--bad);font-weight:600';
        }
        h += '<li style="' + style + '"><code>' + esc(st.label) + '</code> <span style="color:var(--muted);font-size:11px">(' + esc(st.at || '') + dtTxt + ')</span>' + badge + '</li>';
      });
      return h + '</ol>';
    }

    async function startRun(targets, failedOnly) {
      runHistorySelect.value = '';
      LOG_CURSOR = 0;
      WAS_RUNNING = true;
      document.getElementById('consoleOut').innerHTML = '';
      document.getElementById('stepsBody').innerHTML = '<div style="color:var(--muted)">Starting test run...</div>';
      switchTab('stepsPanel');
      const tset = new Set(targets || []);
      for (const t of ALL_TESTS) {
        const match = failedOnly ? t.status === 'failed' : (!tset.size || tset.has(t.nodeid) || tset.has(t.module));
        if (match) { t.status = 'queued'; t.duration = 0; patchRowInPlace(t); }
      }
      updateChips();
      const res = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          env: envSelect.value,
          targets: targets || [],
          failed_only: !!failedOnly,
          long_timeouts: document.getElementById('longChk').checked
        })
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        alert(d.error || 'Could not start run');
        return;
      }
      pollStatus();
    }

    async function pollStatus() {
      if (POLL_TIMER) clearTimeout(POLL_TIMER);
      let s;
      try {
        const res = await fetch('/api/status?since=' + LOG_CURSOR);
        if (!res.ok) throw new Error('HTTP ' + res.status);
        s = await res.json();
        document.getElementById('connBanner').hidden = true;
      } catch {
        document.getElementById('connBanner').hidden = false;
        POLL_TIMER = setTimeout(pollStatus, 3000);
        return;
      }

      if (s.lines && s.lines.length) {
        appendLogLines(s.lines);
        LOG_CURSOR = s.total_lines;
      }
      document.getElementById('elapsedTxt').textContent = s.elapsed_sec + 's';
      document.getElementById('stopBtn').disabled = !s.running;
      document.getElementById('runAllBtn').disabled = s.running;
      document.getElementById('runVisBtn').disabled = s.running;
      document.getElementById('rerunBtn').disabled = s.running;
      updateSelBtn();

      const prevCur = CURRENT_NODEID;
      CURRENT_NODEID = s.current_nodeid || '';
      if (prevCur !== CURRENT_NODEID) {
        const pObj = ALL_TESTS.find(x => x.nodeid === prevCur);
        if (pObj) patchRowInPlace(pObj);
        const cObj = ALL_TESTS.find(x => x.nodeid === CURRENT_NODEID);
        if (cObj) patchRowInPlace(cObj);
      }
      const curObj = ALL_TESTS.find(x => x.nodeid === CURRENT_NODEID);
      document.getElementById('currentTestTxt').textContent = (s.running && CURRENT_NODEID)
        ? ('Running: ' + (curObj ? curObj.display_name : CURRENT_NODEID.split('::').pop()))
        : '';

      const doneCount = (s.live_results || []).length;
      const tot = s.expected_total || 0;
      if (tot > 0 && (s.running || doneCount > 0)) {
        const pct = Math.min(100, Math.round((doneCount / tot) * 100));
        document.getElementById('progTxt').textContent = doneCount + '/' + tot + ' (' + pct + '%)';
        document.getElementById('progFill').style.width = pct + '%';
      } else {
        document.getElementById('progTxt').textContent = '';
        document.getElementById('progFill').style.width = '0%';
      }

      const steps = s.current_steps || [];
      if (s.running) {
        document.getElementById('stepsTabBtn').textContent = 'Steps' + (steps.length ? ' (' + steps.length + ')' : '');
        const title = curObj ? curObj.display_name : (CURRENT_NODEID ? CURRENT_NODEID.split('::').pop() : 'Starting...');
        document.getElementById('stepsBody').innerHTML =
          '<div style="margin-bottom:8px"><strong>Executing:</strong> ' + esc(title) + '</div>' +
          (renderStepsList(steps, false, true) || '<div style="color:var(--muted)">Waiting for first step...</div>');
      }

      if (s.live_results && s.live_results.length) {
        const byId = new Map(s.live_results.map(r => [r.nodeid, r]));
        let patchedAny = false;
        for (const t of ALL_TESTS) {
          const r = byId.get(t.nodeid);
          if (r && (t.status !== r.status || t.duration !== r.duration || t.error !== r.error)) {
            t.status = r.status; t.duration = r.duration; t.error = r.error; t.steps = r.steps || [];
            t.console_logs = r.console_logs || []; t.network_logs = r.network_logs || [];
            t.console_errors = r.console_errors || []; t.failed_requests = r.failed_requests || [];
            if (!patchRowInPlace(t)) patchedAny = true;
          }
        }
        updateChips();
        if (patchedAny && ACTIVE_STATUS !== 'all') renderTree();
        const p = s.live_results.filter(r => r.status === 'passed').length;
        const f = s.live_results.filter(r => r.status === 'failed').length;
        const sk = s.live_results.filter(r => r.status === 'skipped').length;
        document.getElementById('liveCounts').textContent = p + ' passed · ' + f + ' failed · ' + sk + ' skipped';
      }

      const stEl = document.getElementById('runState');
      if (s.running) {
        WAS_RUNNING = true;
        stEl.textContent = 'Running (' + s.env.toUpperCase() + ')';
        stEl.style.color = 'var(--warn)';
        POLL_TIMER = setTimeout(pollStatus, 800);
      } else {
        CURRENT_NODEID = '';
        if (s.exit_code === 0) { stEl.textContent = 'Passed'; stEl.style.color = 'var(--ok)'; }
        else if (s.exit_code !== null) { stEl.textContent = 'Finished (exit ' + s.exit_code + ')'; stEl.style.color = 'var(--bad)'; }
        else { stEl.textContent = 'Ready'; stEl.style.color = 'var(--text)'; }

        let links = '';
        if (s.last_report_url) links += '<a class="link-btn" href="' + esc(s.last_report_url) + '" target="_blank">HTML Report ↗</a>';
        if (s.last_evidence_url) links += '<a class="link-btn" href="' + esc(s.last_evidence_url) + '" target="_blank">Failures ↗</a>';
        document.getElementById('resultLinks').innerHTML = links;

        if (WAS_RUNNING) {
          WAS_RUNNING = false;
          await loadTests();
          const lastRunIds = new Set((s.live_results || []).map(r => r.nodeid));
          const firstFail = ALL_TESTS.find(t => lastRunIds.has(t.nodeid) && t.status === 'failed');
          const firstRan = firstFail || ALL_TESTS.find(t => lastRunIds.has(t.nodeid));
          if (firstRan) {
            selectTest(firstRan.nodeid, !!firstFail);
          }
        }
      }
    }

    document.getElementById('runAllBtn').addEventListener('click', () => startRun([], false));
    document.getElementById('runVisBtn').addEventListener('click', () => {
      const visIds = getVisibleTests().map(t => t.nodeid);
      if (visIds.length) startRun(visIds, false);
    });
    document.getElementById('runSelBtn').addEventListener('click', () => startRun(Array.from(SELECTED), false));
    document.getElementById('rerunBtn').addEventListener('click', () => startRun([], true));
    document.getElementById('stopBtn').addEventListener('click', () => fetch('/api/stop', { method: 'POST' }));
    document.getElementById('clearSessBtn').addEventListener('click', async () => {
      await fetch('/api/clear-session', { method: 'POST' });
      runHistorySelect.value = '';
      await loadTests();
    });
    runHistorySelect.addEventListener('change', loadTests);
    document.getElementById('refreshBtn').addEventListener('click', loadTests);
    document.getElementById('selFailBtn').addEventListener('click', () => {
      ALL_TESTS.filter(x => x.status === 'failed').forEach(x => SELECTED.add(x.nodeid));
      renderTree();
    });
    document.getElementById('expandAllBtn').addEventListener('click', () => {
      COLLAPSED.clear(); saveCollapsed();
      document.querySelectorAll('.mod-body').forEach(b => b.hidden = false);
    });
    document.getElementById('collapseAllBtn').addEventListener('click', () => {
      document.querySelectorAll('.mod-group code').forEach(c => COLLAPSED.add(c.textContent));
      saveCollapsed();
      document.querySelectorAll('.mod-body').forEach(b => b.hidden = true);
    });
    document.getElementById('clearSelBtn').addEventListener('click', () => { SELECTED.clear(); renderTree(); });
    document.getElementById('searchTests').addEventListener('input', renderTree);
    document.querySelectorAll('#statusChips .ftab').forEach(c => c.addEventListener('click', () => {
      ACTIVE_STATUS = c.dataset.st;
      try { localStorage.setItem('uiModeFilter', ACTIVE_STATUS); } catch {}
      renderTree();
    }));

    document.querySelectorAll('.cfilter').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('.cfilter').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      LOG_FILTER = b.dataset.cf;
      applyConsoleFilter();
    }));
    document.getElementById('logSearch').addEventListener('input', applyConsoleFilter);

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
        e.preventDefault();
        document.getElementById('searchTests').focus();
      } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (document.activeElement && document.activeElement.tagName === 'INPUT') return;
        const vis = getVisibleTests();
        if (!vis.length) return;
        e.preventDefault();
        const idx = vis.findIndex(t => t.nodeid === ACTIVE_NODEID);
        const next = e.key === 'ArrowDown' ? vis[Math.min(vis.length - 1, idx + 1)] : vis[Math.max(0, idx - 1)];
        if (next) selectTest(next.nodeid, false);
      } else if (e.key === 'Enter' && ACTIVE_NODEID && document.activeElement.tagName !== 'BUTTON' && document.activeElement.tagName !== 'INPUT') {
        switchTab('inspectPanel');
      }
    });

    document.getElementById('diagBtn').addEventListener('click', async () => {
      const dlg = document.getElementById('diagDlg');
      const body = document.getElementById('diagBody');
      body.textContent = 'Checking...';
      dlg.showModal();
      const res = await fetch('/api/diagnose');
      const data = await res.json();
      body.innerHTML = (data.checks || []).map(c =>
        '<div style="padding:8px 10px;border:1px solid var(--line);border-radius:6px;margin-bottom:8px;background:var(--surface-2)">' +
        '<strong style="color:' + (c.ok ? 'var(--ok)' : 'var(--bad)') + '">' + (c.ok ? '✓ ' : '✗ ') + esc(c.name) + '</strong>' +
        '<div style="color:var(--muted);font-size:12px;margin-top:2px"><code>' + esc(c.detail) + '</code></div></div>'
      ).join('');
    });

    loadTests().then(pollStatus);
  </script>
</body>
</html>"""
