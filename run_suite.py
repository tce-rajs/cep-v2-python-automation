"""Suite runner for QA, Ultra, Localhost with Failure Evidence, --failed rerun, and History Dashboard."""
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlparse
import urllib.request
import webbrowser

from utils.env_switcher import switch_env
from utils.report_builder import (
    LAST_RESULTS_FILE,
    REPORTS_DIR,
    load_history,
    rebuild_history_dashboard,
    save_history,
    finalize_run_report,
)
from utils.ui_mode import RUNNER, clear_session, diagnose_environment, discover_tests, launch_trace_viewer, list_recent_runs, render_ui_html

ROOT_DIR = Path(__file__).resolve().parent


def _delete_folders(folders: list[str]) -> list[str]:
    deleted = []
    history = load_history()
    for folder in folders:
        target = (REPORTS_DIR / folder).resolve()
        if not folder or target.parent != REPORTS_DIR.resolve() or not target.exists():
            continue
        shutil.rmtree(target, ignore_errors=True)
        deleted.append(folder)
    if deleted:
        deleted_set = set(deleted)
        save_history([h for h in history if h.get("folder") not in deleted_set])
        rebuild_history_dashboard()
    return deleted


def serve_reports(port: int = 8765, open_ui: bool = False) -> int:
    # Single-instance check: if UI Mode / Dashboard server is already running, reuse it
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1) as resp:
            if resp.status == 200 and "running" in resp.read().decode("utf-8", errors="ignore"):
                url = f"http://127.0.0.1:{port}/{'ui.html' if open_ui else 'index.html'}"
                print(f"[REUSE]    {url}")
                if open_ui:
                    webbrowser.open(url)
                return 0
    except Exception:
        pass

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    rebuild_history_dashboard()

    class DashboardHandler(SimpleHTTPRequestHandler):
        def _send_json(self, payload: dict, status: int = 200) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                return json.loads(raw.decode("utf-8"))
            except Exception:
                return {}

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/ui.html":
                body = render_ui_html().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/tests":
                qs = parse_qs(parsed.query)
                last_run = (qs.get("last_run") or ["0"])[0] == "1"
                run_folder = (qs.get("run") or [""])[0]
                self._send_json({
                    "tests": discover_tests(include_history=last_run, run_folder=run_folder),
                    "runs": list_recent_runs(),
                })
                return
            if parsed.path == "/api/diagnose":
                self._send_json({"checks": diagnose_environment()})
                return
            if parsed.path == "/api/status":
                since = int((parse_qs(parsed.query).get("since") or ["0"])[0] or "0")
                self._send_json(RUNNER.status_snapshot(since_line=since))
                return
            super().do_GET()

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/run":
                body = self._read_json()
                env_name = str(body.get("env", "qa")).lower()
                if env_name not in ("qa", "ultra", "localhost"):
                    self._send_json({"error": "Invalid environment"}, status=400)
                    return
                ok, msg = RUNNER.start_run(
                    env_name=env_name,
                    targets=body.get("targets") or [],
                    keyword=str(body.get("keyword", "")),
                    failed_only=bool(body.get("failed_only", False)),
                    long_timeouts=bool(body.get("long_timeouts", False)),
                )
                self._send_json({"ok": ok, "error": "" if ok else msg}, status=200 if ok else 409)
                return
            if parsed.path == "/api/stop":
                self._send_json({"ok": RUNNER.stop_run()})
                return
            if parsed.path == "/api/clear-session":
                clear_session()
                self._send_json({"ok": True})
                return
            if parsed.path == "/api/open-trace":
                body = self._read_json()
                ok, msg = launch_trace_viewer(str(body.get("trace_rel", "")))
                self._send_json({"ok": ok, "message": msg}, status=200 if ok else 404)
                return
            if parsed.path == "/api/delete-report":
                folder = (parse_qs(parsed.query).get("folder") or [""])[0]
                if not _delete_folders([folder]):
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"deleted")
                return
            if parsed.path == "/api/delete-runs":
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    folders = json.loads(raw.decode("utf-8")).get("folders", [])
                except Exception:
                    folders = []
                deleted = _delete_folders([str(f) for f in folders])
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "deleted": deleted}).encode("utf-8"))
                return
            self.send_response(404)
            self.end_headers()

    class _StrictHTTPServer(ThreadingHTTPServer):
        allow_reuse_address = False

    handler = partial(DashboardHandler, directory=str(REPORTS_DIR))
    server = None
    bound_port = port
    for candidate in range(port, port + 20):
        try:
            server = _StrictHTTPServer(("127.0.0.1", candidate), handler)
            bound_port = candidate
            break
        except OSError:
            continue
    if server is None:
        server = _StrictHTTPServer(("127.0.0.1", 0), handler)
        bound_port = server.server_address[1]

    url = f"http://127.0.0.1:{bound_port}/{'ui.html' if open_ui else 'index.html'}"
    print(f"[{'UI MODE' if open_ui else 'DASHBOARD'}] {url}  (Ctrl+C to stop)")
    if open_ui:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[DASHBOARD] Stopped.")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python run_suite.py <qa|ultra|localhost|ui|serve|rebuild> [--failed] [extra pytest args...]")
        return 1

    target = sys.argv[1].lower()
    if target == "serve":
        return serve_reports()
    if target == "ui":
        return serve_reports(open_ui=True)
    if target == "rebuild":
        rebuild_history_dashboard()
        print(f"[REBUILD]  {REPORTS_DIR / 'index.html'}")
        return 0

    extra_args = list(sys.argv[2:])
    if any(a == "-n" or a.startswith("-n") or a.startswith("--numprocesses") for a in extra_args):
        print("[ERROR] Parallel execution (-n / --numprocesses) is not supported (shared Electron & tce_settings.json).")
        return 2
    is_rerun = "--failed" in extra_args
    if is_rerun:
        extra_args.remove("--failed")
        last_failed = []
        if LAST_RESULTS_FILE.exists():
            try:
                last_failed = [r for r in json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8")) if r.get("status") == "failed"]
            except Exception:
                last_failed = []
        if not last_failed:
            print("[SKIP] No failed tests found in the last run. Nothing to rerun.")
            return 0
        extra_args.append("--lf")

    switch_env(target)

    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    report_dir = REPORTS_DIR / f"{stamp}_{target}"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_html = report_dir / "report.html"

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        f"--html={report_html}",
        "--self-contained-html",
        *extra_args,
    ]
    print(f"[RUN] {' '.join(cmd)}")
    started = time.time()
    interrupted = False
    returncode = 130
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR))
        returncode = proc.returncode
    except KeyboardInterrupt:
        interrupted = True
        print("\n[INTERRUPTED] Finalizing partial run report...", flush=True)
    elapsed = time.time() - started

    run_type = "interrupted" if interrupted else ("rerun" if is_rerun else ("targeted" if extra_args else "full"))
    entry = finalize_run_report(target, report_dir, elapsed, run_type=run_type)
    print(f"[REPORT]   {report_html}")
    if entry.get("has_evidence"):
        print(f"[EVIDENCE] {report_dir / 'evidence' / 'index.html'} ({entry['failed']} failure(s))")
    print(f"[SUMMARY]  {REPORTS_DIR / f'LATEST-{target.upper()}-RUN-REPORT.md'}")
    print(f"[HISTORY]  {REPORTS_DIR / 'index.html'}")
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
