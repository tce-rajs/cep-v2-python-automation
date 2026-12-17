"""Pytest fixtures, failure evidence collection (screenshot, trace, console/network errors), and run tracking."""
import asyncio
from datetime import datetime
import json
import linecache
import os
from pathlib import Path
import re
import shutil
import sys
import time
import pytest
from playwright.sync_api import sync_playwright

from config.class_map import get_class_map
from config.test_data import get_env, get_env_name
from pages.client_helper import apply_class_map, sign_in_with_pin, wait_for_board_to_settle
from utils.app_launcher import launch_electron_client

ROOT_DIR = Path(__file__).resolve().parent
REPORTS_DIR = ROOT_DIR / "reports"
ACTIVE_EVIDENCE_DIR = REPORTS_DIR / ".active_evidence"
LAST_RESULTS_FILE = REPORTS_DIR / ".last_run_results.json"
META_FILE = REPORTS_DIR / ".current_run_meta.json"

CURRENT_TEST_FILE = REPORTS_DIR / ".current_test.json"

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


TESTS_DIR_STR = str((ROOT_DIR / "tests").resolve()).lower()


def _install_test_step_tracer():
    def _trace(frame, event, arg):
        if event == "call":
            fn = os.path.abspath(frame.f_code.co_filename).lower()
            if fn.startswith(TESTS_DIR_STR):
                return _trace
            return None
        if event == "line":
            fn = frame.f_code.co_filename
            if os.path.abspath(fn).lower().startswith(TESTS_DIR_STR):
                src = linecache.getline(fn, frame.f_lineno).strip()
                if src and not src.startswith(("#", "@", "def ", "class ", "else:", "try:", "finally:", '"""', "'''")):
                    log_step(f"L{frame.f_lineno}: {src[:140]}")
        return _trace

    sys.settrace(_trace)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    _install_test_step_tracer()
    try:
        yield
    finally:
        sys.settrace(None)


def pytest_configure(config):
    numproc = getattr(config.option, "numprocesses", None)
    if hasattr(config, "workerinput") or (numproc is not None and str(numproc) not in ("0", "None", "")):
        raise pytest.UsageError(
            "Parallel execution (-n) is not supported: Electron, C:\\Users\\Public\\tce_settings.json, "
            "and teacher account state are shared singletons."
        )


def pytest_collection_modifyitems(config, items):
    for item in items:
        xb = item.get_closest_marker("xfail_bug")
        if xb is not None and item.get_closest_marker("xfail") is None:
            reason = xb.kwargs.get("reason") or (xb.args[0] if xb.args else "Known Defect")
            item.add_marker(pytest.mark.xfail(reason=str(reason)))
        blk = item.get_closest_marker("blocked")
        if blk is not None and item.get_closest_marker("skip") is None:
            reason = blk.kwargs.get("reason") or (blk.args[0] if blk.args else "Blocked")
            item.add_marker(pytest.mark.skip(reason=f"BLOCKED: {reason}"))


def pytest_sessionstart(session):
    if ACTIVE_EVIDENCE_DIR.exists():
        shutil.rmtree(ACTIVE_EVIDENCE_DIR, ignore_errors=True)
    ACTIVE_EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    LAST_RESULTS_FILE.write_text("[]", encoding="utf-8")
    META_FILE.write_text(json.dumps({"build_version": "unknown"}), encoding="utf-8")
    CURRENT_TEST_FILE.write_text("{}", encoding="utf-8")


def log_step(label: str) -> None:
    """Record a live execution step with elapsed delta into .current_test.json and flush to stdout."""
    try:
        now = time.time()
        data = json.loads(CURRENT_TEST_FILE.read_text(encoding="utf-8")) if CURRENT_TEST_FILE.exists() else {}
        steps = data.get("steps") or []
        if label.startswith("L") and any(s.get("label") == label for s in steps[-3:]):
            return
        print(f"\n[STEP] {label}", flush=True)
        prev_ts = steps[-1].get("ts", data.get("started_at", now)) if steps else data.get("started_at", now)
        dt = round(max(0.0, now - float(prev_ts)), 2)
        steps.append({"label": label, "at": datetime.now().strftime("%H:%M:%S"), "ts": now, "dt": dt})
        data["steps"] = steps[-40:]
        CURRENT_TEST_FILE.write_text(json.dumps(data), encoding="utf-8")
    except Exception:
        pass


def pytest_runtest_logstart(nodeid, location):
    try:
        CURRENT_TEST_FILE.write_text(
            json.dumps({"nodeid": nodeid, "started_at": time.time(), "steps": []}),
            encoding="utf-8",
        )
    except Exception:
        pass


def pytest_sessionfinish(session, exitstatus):
    try:
        CURRENT_TEST_FILE.write_text("{}", encoding="utf-8")
    except Exception:
        pass


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

    if rep.when == "call" or (rep.when == "setup" and rep.failed):
        # Capture exact failure moment BEFORE any fixture teardown runs (like JS failure-shot.js)
        if rep.failed and not getattr(rep, "wasxfail", None):
            pg = getattr(item, "_active_page", None)
            if pg is not None:
                safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", item.name)[:80]
                ev_dir = ACTIVE_EVIDENCE_DIR / safe_name
                ev_dir.mkdir(parents=True, exist_ok=True)
                try:
                    pg.screenshot(path=str(ev_dir / "failure-moment.png"))
                except Exception:
                    pass
                try:
                    item._failure_page_meta = {
                        "page_url": pg.url,
                        "page_title": pg.title(),
                        "visible_text": (pg.evaluate("() => (document.body && document.body.innerText) || ''") or "")[:2000],
                    }
                except Exception:
                    item._failure_page_meta = {}

        try:
            existing = json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8")) if LAST_RESULTS_FILE.exists() else []
        except Exception:
            existing = []

        if getattr(rep, "wasxfail", None):
            status = "xfail" if rep.failed else "xpass"
        elif rep.skipped:
            is_blocked = item.get_closest_marker("blocked") is not None or "BLOCKED" in str(rep.longrepr or "").upper()
            status = "blocked" if is_blocked else "skipped"
        elif rep.failed:
            status = "failed"
        else:
            status = "passed"

        current_steps = []
        if CURRENT_TEST_FILE.exists():
            try:
                current_steps = json.loads(CURRENT_TEST_FILE.read_text(encoding="utf-8")).get("steps", [])
            except Exception:
                current_steps = []

        net_con = getattr(item, "_net_console_data", None) or {}
        existing.append(
            {
                "nodeid": item.nodeid,
                "name": item.name,
                "module": item.nodeid.split("::")[0],
                "status": status,
                "duration": round(float(rep.duration or 0.0), 2),
                "error": _strip_ansi(str(rep.longrepr or ""))[:4000] if rep.failed else "",
                "steps": current_steps,
                "console_logs": list(net_con.get("console_logs", []))[-40:],
                "network_logs": list(net_con.get("network_logs", []))[-40:],
                "console_errors": list(net_con.get("console_errors", []))[-15:],
                "failed_requests": list(net_con.get("failed_requests", []))[-15:],
            }
        )
        LAST_RESULTS_FILE.write_text(json.dumps(existing, indent=2), encoding="utf-8")


@pytest.fixture(scope="session")
def pw():
    with sync_playwright() as p:
        yield p


def _stop_tracing_safely(app_client, path: str | None = None, timeout_sec: float = 5.0) -> None:
    """Stop Playwright tracing with a bounded timeout so Electron teardown cannot hang."""
    async def _do_stop():
        await asyncio.wait_for(app_client.context._impl_obj.tracing.stop(path=path), timeout=timeout_sec)

    try:
        app_client.playwright._sync(_do_stop())
    except Exception:
        pass


@pytest.fixture
def client(pw, request):
    log_step("Launching Tata ClassEdge School.exe")
    app_client = launch_electron_client(pw)
    log_step("Desktop app launched")
    page = app_client.page
    request.node._active_page = page
    request.node._cleanups = []

    console_errors: list[str] = []
    console_logs: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    network_logs: list[dict] = []
    request.node._net_console_data = {
        "console_errors": console_errors,
        "console_logs": console_logs,
        "failed_requests": failed_requests,
        "network_logs": network_logs,
    }

    def _on_console(msg):
        mtype = (msg.type or "log").upper()
        text = (msg.text or "")[:300]
        console_logs.append(f"[{mtype}] {text}")
        if msg.type == "error":
            console_errors.append(text)

    def _on_pageerror(err):
        txt = str(err)[:300]
        page_errors.append(txt)
        console_logs.append(f"[PAGEERROR] {txt}")

    def _on_response(resp):
        rtype = resp.request.resource_type
        if rtype in ("xhr", "fetch", "document") or resp.status >= 400:
            network_logs.append({
                "status": resp.status,
                "method": resp.request.method,
                "type": rtype,
                "url": resp.url[:220],
            })
        if resp.status >= 400:
            failed_requests.append(f"{resp.status} {resp.request.method} {resp.url[:180]}")

    def _on_req_failed(req):
        err_txt = req.failure or "failed"
        network_logs.append({
            "status": 0,
            "method": req.method,
            "type": req.resource_type,
            "url": f"{req.url[:180]} ({err_txt})",
        })
        failed_requests.append(f"FAILED {req.method} {req.url[:180]} ({err_txt})")

    page.on("console", _on_console)
    page.on("pageerror", _on_pageerror)
    page.on("response", _on_response)
    page.on("requestfailed", _on_req_failed)

    tracing_started = False
    try:
        app_client.context.tracing.start(screenshots=True, snapshots=True, sources=True)
        tracing_started = True
    except Exception:
        pass

    # Capture live build version once if visible
    try:
        meta = json.loads(META_FILE.read_text(encoding="utf-8")) if META_FILE.exists() else {}
        if meta.get("build_version", "unknown") == "unknown":
            ver_loc = page.locator('[data-qa-id="wb-header-version-text"]')
            if ver_loc.is_visible():
                meta["build_version"] = ver_loc.inner_text().strip()
                META_FILE.write_text(json.dumps(meta), encoding="utf-8")
    except Exception:
        pass

    yield app_client

    rep = getattr(request.node, "rep_call", None) or getattr(request.node, "rep_setup", None)
    is_unexpected_fail = bool(rep and rep.failed and not getattr(rep, "wasxfail", None))

    if is_unexpected_fail:
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", request.node.name)[:80]
        ev_dir = ACTIVE_EVIDENCE_DIR / safe_name
        ev_dir.mkdir(parents=True, exist_ok=True)

        moment_shot = ev_dir / "failure-moment.png"
        std_shot = ev_dir / "screenshot.png"
        if moment_shot.exists() and not std_shot.exists():
            shutil.copy2(moment_shot, std_shot)
        elif not std_shot.exists():
            try:
                page.screenshot(path=str(std_shot))
            except Exception:
                pass

        if tracing_started:
            _stop_tracing_safely(app_client, path=str(ev_dir / "trace.zip"), timeout_sec=10.0)
            tracing_started = False

        meta = {}
        try:
            meta = json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

        page_meta = getattr(request.node, "_failure_page_meta", {}) or {}
        current_steps = []
        if CURRENT_TEST_FILE.exists():
            try:
                current_steps = json.loads(CURRENT_TEST_FILE.read_text(encoding="utf-8")).get("steps", [])
            except Exception:
                current_steps = []
        evidence_data = {
            "test_name": request.node.name,
            "nodeid": request.node.nodeid,
            "environment": get_env_name(),
            "build_version": meta.get("build_version", "unknown"),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "page_url": page_meta.get("page_url", ""),
            "page_title": page_meta.get("page_title", ""),
            "visible_text": page_meta.get("visible_text", ""),
            "steps": current_steps,
            "error": _strip_ansi(str(rep.longrepr or ""))[:4000],
            "console_logs": console_logs[-40:],
            "network_logs": network_logs[-40:],
            "console_errors": console_errors[-15:],
            "page_errors": page_errors[-15:],
            "failed_requests": failed_requests[-15:],
        }
        (ev_dir / "evidence.json").write_text(json.dumps(evidence_data, indent=2), encoding="utf-8")

    # Run per-test artifact cleanups AFTER failure screenshot/trace/evidence are captured
    for fn in reversed(getattr(request.node, "_cleanups", [])):
        try:
            fn()
        except Exception as exc:
            print(f"[CLEANUP WARN] {request.node.name}: {exc}", flush=True)

    if tracing_started:
        _stop_tracing_safely(app_client, path=None, timeout_sec=4.0)

    app_client.close()


@pytest.fixture
def cleanup(request):
    """Register per-test cleanup callbacks that run after failure evidence is captured."""
    def _register(fn):
        if not hasattr(request.node, "_cleanups"):
            request.node._cleanups = []
        request.node._cleanups.append(fn)
    return _register


@pytest.fixture
def guest_page(client):
    log_step("Running guest mode test")
    return client.page


@pytest.fixture
def teacher(client, request):
    mark_cm = request.node.get_closest_marker("class_map")
    cm_key = mark_cm.args[0] if mark_cm else "default"
    mark_pin = request.node.get_closest_marker("pin_env")

    entry = get_class_map(cm_key)
    pin_var = mark_pin.args[0] if mark_pin else entry.get("account", "VALID_PIN")
    pin = get_env(pin_var, required=True)

    log_step("Signing in as teacher (PIN)")
    sign_in_with_pin(client.page, pin)
    log_step("Waiting for whiteboard to settle")
    wait_for_board_to_settle(client.page)
    log_step(f"Selecting class/topic ({cm_key})")
    apply_class_map(client.page, cm_key)
    log_step("Executing test steps")
    return client.page
