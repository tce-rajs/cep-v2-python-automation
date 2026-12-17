"""Builds Failure Evidence Index, Markdown summaries, Build-to-Build comparisons, and All-Runs History Dashboard."""
from collections import Counter, defaultdict
from datetime import datetime
import html
import json
from pathlib import Path
import re
import shutil

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT_DIR / "reports"
ACTIVE_EVIDENCE_DIR = REPORTS_DIR / ".active_evidence"
LAST_RESULTS_FILE = REPORTS_DIR / ".last_run_results.json"
META_FILE = REPORTS_DIR / ".current_run_meta.json"
HISTORY_FILE = REPORTS_DIR / "history.json"


def load_history() -> list[dict]:
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_history(entries: list[dict]) -> None:
    HISTORY_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def fmt_duration(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


_SMALL_WORDS = {"and", "or", "the", "of", "in", "on", "to", "for", "with", "via", "per", "a", "an"}


def format_test_title(raw_name: str) -> tuple[str, str]:
    """Convert pytest name like 'test_st_wb_01_pen_stroke_and_save' into ('ST-WB-01', 'Pen Stroke and Save')."""
    base = (raw_name or "").strip()
    param = ""
    if "[" in base:
        base, param = base.split("[", 1)
        param = f" [{param}"
    if base.startswith("test_"):
        base = base[5:]

    m = re.match(r"^([a-z]+)_([a-z]+)_(\d+[a-z]?)(?:_(.+))?$", base, re.I)
    if m:
        tc_id = f"{m.group(1).upper()}-{m.group(2).upper()}-{m.group(3).upper()}"
        rest = m.group(4) or ""
    else:
        m2 = re.match(r"^(setup)_(\d+[a-z]?)(?:_(.+))?$", base, re.I)
        if m2:
            tc_id = f"{m2.group(1).upper()}-{m2.group(2).upper()}"
            rest = m2.group(3) or ""
        else:
            tc_id = ""
            rest = base

    words = [w for w in rest.split("_") if w]
    pretty_words = []
    for i, w in enumerate(words):
        lw = w.lower()
        if lw in ("pdf", "qr", "ai", "ui", "url", "pin", "api"):
            pretty_words.append(w.upper())
        elif i > 0 and lw in _SMALL_WORDS:
            pretty_words.append(lw)
        else:
            pretty_words.append(w.capitalize())
    title = (" ".join(pretty_words) + param).strip() or raw_name
    return tc_id, title


def classify_failure(error_text: str, failed_requests: list[str] | None = None, console_errors: list[str] | None = None) -> str:
    err = (error_text or "").lower()
    reqs = " ".join(failed_requests or []).lower()
    cons = " ".join(console_errors or []).lower()
    combined = f"{err}\n{reqs}\n{cons}"

    if any(k in combined for k in ("err_connection", "econnrefused", "net::err", "502 ", "503 ", "504 ", "500 internal", "failed to fetch", "networkerror")):
        return "Environment / Server"
    if failed_requests and any(code in reqs for code in ("500 ", "502 ", "503 ", "504 ", "404 ", "400 ")):
        if "timeout" not in err and "locator" not in err:
            return "Environment / Server"
    if any(k in err for k in ("timeouterror", "timeout ", "waiting for locator", "strict mode violation", "targetclosederror", "element is not attached", "intercepts pointer events")):
        return "Automation / Selector / Timeout"
    if any(k in err for k in ("test_data", "no data", "not found in", "empty state")):
        return "Test Data"
    if "assertionerror" in err or "assert " in err:
        return "Product Defect"
    return "Automation / Selector / Timeout"


def _extract_short_reason(error_text: str) -> str:
    if not error_text:
        return "Test failed without error details."
    lines = [ln.strip() for ln in error_text.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if ln.startswith(("E   ", "AssertionError:", "playwright.", "TimeoutError:")):
            return ln.removeprefix("E   ").strip()[:260]
    for ln in lines:
        if "Error:" in ln or "Exception:" in ln:
            return ln[:260]
    return lines[-1][:260] if lines else "Test failed."


def _compute_modules(results: list[dict]) -> list[dict]:
    by_mod = defaultdict(lambda: {"module": "", "total": 0, "passed": 0, "failed": 0, "xfail": 0, "xpass": 0, "blocked": 0, "skipped": 0, "duration": 0.0})
    for r in results:
        mod = r.get("module", "unknown")
        m = by_mod[mod]
        m["module"] = mod
        m["total"] += 1
        m["duration"] += float(r.get("duration", 0.0) or 0.0)
        st = r.get("status", "")
        if st in ("passed", "failed", "xfail", "xpass", "blocked", "skipped"):
            m[st] += 1
    modules = list(by_mod.values())
    modules.sort(key=lambda x: (-x["failed"], -x["xfail"], x["module"]))
    for m in modules:
        m["duration"] = round(m["duration"], 1)
    return modules


def finalize_run_report(env_name: str, report_dir: Path, duration_sec: float, run_type: str = "full") -> dict:
    results = []
    if LAST_RESULTS_FILE.exists():
        try:
            results = json.loads(LAST_RESULTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            results = []

    meta = {}
    if META_FILE.exists():
        try:
            meta = json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    build_version = meta.get("build_version", "unknown")

    # Move active evidence into report_dir/evidence/
    evidence_dir = report_dir / "evidence"
    evidence_items: list[tuple[str, dict]] = []
    if ACTIVE_EVIDENCE_DIR.exists():
        folders = [p for p in ACTIVE_EVIDENCE_DIR.iterdir() if p.is_dir()]
        if folders:
            evidence_dir.mkdir(parents=True, exist_ok=True)
            for folder in sorted(folders):
                dest = evidence_dir / folder.name
                shutil.move(str(folder), str(dest))
                ev_json = dest / "evidence.json"
                if ev_json.exists():
                    evidence_items.append((folder.name, json.loads(ev_json.read_text(encoding="utf-8"))))

    # Counts
    passed = sum(1 for r in results if r["status"] == "passed")
    failed = sum(1 for r in results if r["status"] == "failed")
    xfail = sum(1 for r in results if r["status"] == "xfail")
    xpass = sum(1 for r in results if r["status"] == "xpass")
    blocked = sum(1 for r in results if r["status"] == "blocked")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    total = len(results)

    modules = _compute_modules(results)

    # Failure categories
    cat_counts: Counter = Counter()
    ev_by_name = {ev.get("test_name"): ev for _, ev in evidence_items}
    for r in results:
        if r.get("status") == "failed":
            ev = ev_by_name.get(r.get("name"), {})
            cat = classify_failure(r.get("error", ""), ev.get("failed_requests"), ev.get("console_errors"))
            cat_counts[cat] += 1

    # Build-to-build comparison with previous run on same environment
    history = load_history()
    prev_same_env = next((h for h in reversed(history) if h.get("env") == env_name), None)
    failed_names = {r["name"] for r in results if r["status"] == "failed"}
    prev_failed_names = set(prev_same_env.get("failed_tests", [])) if prev_same_env else set()
    new_failures = sorted(failed_names - prev_failed_names)
    fixed_failures = sorted(prev_failed_names - failed_names) if prev_same_env else []

    # Generate evidence/index.html + reports/failure-moments/
    if evidence_items:
        _write_evidence_html(evidence_dir, env_name, build_version, evidence_items)
        moments_dir = REPORTS_DIR / "failure-moments"
        moments_dir.mkdir(parents=True, exist_ok=True)
        for folder_name, ev in evidence_items:
            tc_id, _ = format_test_title(ev.get("test_name", folder_name))
            src_shot = evidence_dir / folder_name / "failure-moment.png"
            if not src_shot.exists():
                src_shot = evidence_dir / folder_name / "screenshot.png"
            if src_shot.exists():
                out_name = f"{tc_id or folder_name}.png"
                shutil.copy2(src_shot, moments_dir / out_name)
        (report_dir / "OPEN-EVIDENCE.cmd").write_text('@start "" "%~dp0evidence\\index.html"\r\n', encoding="utf-8")

    (report_dir / "OPEN-REPORT.cmd").write_text('@start "" "%~dp0report.html"\r\n', encoding="utf-8")

    # Save per-run metadata for rich dashboard inspection
    run_meta = {
        "folder": report_dir.name,
        "env": env_name,
        "run_type": run_type,
        "build_version": build_version,
        "duration_sec": round(duration_sec, 1),
        "modules": modules,
        "failure_categories": dict(cat_counts),
        "new_failures": new_failures,
        "fixed_failures": fixed_failures,
    }
    (report_dir / "run_meta.json").write_text(json.dumps(run_meta, indent=2), encoding="utf-8")
    if results:
        (report_dir / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Generate Markdown report
    md_lines = [
        f"# CEP v2 Python Test Report ({env_name.upper()})",
        "",
        f"- **Timestamp:** `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
        f"- **Environment:** `{env_name}`",
        f"- **Run Type:** `{run_type}`",
        f"- **App Build:** `{build_version}`",
        f"- **Duration:** `{round(duration_sec, 1)}s` (`{fmt_duration(duration_sec)}`)",
        f"- **Report Folder:** `reports/{report_dir.name}/`",
        "",
        "## Executive Summary",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| **Total** | **{total}** |",
        f"| **Passed** | **{passed}** |",
        f"| **Failed** | **{failed}** |",
        f"| **Known Defects (`XFail`)** | **{xfail}** |",
        f"| **XPass** | **{xpass}** |",
        f"| **Blocked** | **{blocked}** |",
        f"| **Skipped** | **{skipped}** |",
        "",
    ]

    if prev_same_env:
        md_lines += [
            "## Build-to-Build Comparison",
            f"- **Previous Run:** `{prev_same_env['folder']}` (`{prev_same_env.get('build_version', 'unknown')}`) — Passed: {prev_same_env['passed']}, Failed: {prev_same_env['failed']}",
            f"- **Current Run:** `{report_dir.name}` (`{build_version}`) — Passed: {passed}, Failed: {failed}",
            f"- **New Failures ({len(new_failures)}):** {', '.join(new_failures) if new_failures else 'None'}",
            f"- **Recovered / Fixed ({len(fixed_failures)}):** {', '.join(fixed_failures) if fixed_failures else 'None'}",
            "",
        ]

    md_lines += [
        "## Module-by-Module Results",
        "",
        "| Module | Total | Passed | Failed | XFail | Blocked | Skipped | Time |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for st in modules:
        md_lines.append(
            f"| `{st['module']}` | {st['total']} | {st['passed']} | {st['failed']} | {st['xfail']} | {st.get('blocked', 0)} | {st['skipped']} | `{st['duration']}s` |"
        )

    md_text = "\n".join(md_lines) + "\n"
    (report_dir / "RUN-SUMMARY.md").write_text(md_text, encoding="utf-8")
    (REPORTS_DIR / f"LATEST-{env_name.upper()}-RUN-REPORT.md").write_text(md_text, encoding="utf-8")

    # Update history & index.html
    entry = {
        "folder": report_dir.name,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "env": env_name,
        "run_type": run_type,
        "build_version": build_version,
        "total": total,
        "passed": passed,
        "failed": failed,
        "xfail": xfail,
        "xpass": xpass,
        "blocked": blocked,
        "skipped": skipped,
        "duration_sec": round(duration_sec, 1),
        "has_evidence": bool(evidence_items),
        "failure_categories": dict(cat_counts),
        "failed_tests": sorted(failed_names),
        "new_failures": new_failures,
        "fixed_failures": fixed_failures,
    }
    history.append(entry)
    save_history(history)
    rebuild_history_dashboard()
    return entry


def _write_evidence_html(evidence_dir: Path, env_name: str, build_version: str, items: list[tuple[str, dict]]) -> None:
    enriched = []
    cat_counts: Counter = Counter()
    for folder_name, ev in items:
        cat = classify_failure(ev.get("error", ""), ev.get("failed_requests"), ev.get("console_errors"))
        cat_counts[cat] += 1
        has_shot = (evidence_dir / folder_name / "screenshot.png").exists()
        has_trace = (evidence_dir / folder_name / "trace.zip").exists()
        raw_name = ev.get("test_name", folder_name)
        tc_id, tc_title = format_test_title(raw_name)
        enriched.append({
            "folder": folder_name,
            "test_name": raw_name,
            "tc_id": tc_id,
            "tc_title": tc_title,
            "nodeid": ev.get("nodeid", folder_name),
            "module": (ev.get("nodeid", "") or "").split("::")[0] or "unknown",
            "timestamp": ev.get("timestamp", ""),
            "category": cat,
            "reason": _extract_short_reason(ev.get("error", "")),
            "error": ev.get("error", ""),
            "page_url": ev.get("page_url", ""),
            "visible_text": ev.get("visible_text", ""),
            "console_errors": ev.get("console_errors", []),
            "failed_requests": ev.get("failed_requests", []),
            "has_shot": has_shot,
            "has_trace": has_trace,
            "trace_cmd": f"playwright show-trace reports/{evidence_dir.parent.name}/evidence/{folder_name}/trace.zip",
        })

    cat_buttons = [f'<button type="button" class="fbtn active" data-cat="all">All ({len(enriched)})</button>']
    for cat, cnt in sorted(cat_counts.items(), key=lambda x: (-x[1], x[0])):
        cat_buttons.append(f'<button type="button" class="fbtn" data-cat="{html.escape(cat)}">{html.escape(cat)} ({cnt})</button>')

    rows_html = []
    for idx, item in enumerate(enriched):
        search_blob = f"{item['tc_id']} {item['tc_title']} {item['test_name']} {item['module']} {item['category']} {item['reason']}".lower()
        shot_cell = (
            f'<button type="button" class="shot-btn" onclick="openInspect({idx})" title="Inspect failure & screenshot">'
            f'<img class="thumb" loading="lazy" src="{html.escape(item["folder"])}/screenshot.png" alt="{html.escape(item["test_name"])}" />'
            f"</button>"
            if item["has_shot"]
            else '<span class="muted">No screenshot</span>'
        )
        trace_link = (
            f'<a href="{html.escape(item["folder"])}/trace.zip">Trace</a>'
            if item["has_trace"]
            else ""
        )
        title_line = f"{html.escape(item['tc_id'])}: {html.escape(item['tc_title'])}" if item["tc_id"] else html.escape(item["tc_title"])
        rows_html.append(
            f"""<tr class="ev-row" data-idx="{idx}" data-cat="{html.escape(item['category'])}" data-search="{html.escape(search_blob)}">
              <td>
                <strong><code>{html.escape(item['tc_id'] or item['test_name'])}</code></strong>
                <div style="margin:3px 0">{title_line}</div>
                <small class="muted"><code>{html.escape(item['module'])}</code></small>
              </td>
              <td><span class="cat-badge">{html.escape(item['category'])}</span></td>
              <td><div class="reason-txt">{html.escape(item['reason'])}</div></td>
              <td>{shot_cell}</td>
              <td class="actions">
                <button type="button" class="btn-sm" onclick="openInspect({idx})">Inspect</button>
                {trace_link}
              </td>
            </tr>"""
        )

    data_json = json.dumps(enriched).replace("</", "<\\/")
    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Failures ({len(enriched)}) — {html.escape(evidence_dir.parent.name)}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      --page: #f5f6f3; --surface: #ffffff; --surface-2: #eef1ed; --text: #252b27;
      --muted: #626c65; --line: #dce1dc; --accent: #456c52; --accent-contrast: #ffffff;
      --negative: #9d453d; --negative-bg: #f7efed; --warning: #805e20; --warning-bg: #f6f1e5;
      max-width: 1400px; margin: 0 auto; padding: 24px 32px 64px;
      background: var(--page); color: var(--text); font: 14px/1.5 "Segoe UI", Arial, sans-serif;
    }}
    body[data-theme="dark"] {{
      --page: #1c201e; --surface: #252a27; --surface-2: #303632; --text: #e7ebe8;
      --muted: #b7c0ba; --line: #414944; --accent: #a4c1ab; --accent-contrast: #1c201e;
      --negative: #e0aaa2; --negative-bg: #403230; --warning: #d9c18a; --warning-bg: #3b372c;
    }}
    a {{ color: var(--accent); text-decoration: none; font-weight: 500; }}
    a:hover {{ text-decoration: underline; }}
    .top {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }}
    h1 {{ margin: 0 0 14px; font-size: 24px; font-weight: 600; }}
    .muted {{ color: var(--muted); }}
    code {{ font-family: Consolas, "Courier New", monospace; font-size: 12px; }}
    .bar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 12px; margin-bottom: 14px; }}
    .fbtn {{ background: var(--surface-2); color: var(--text); border: 1px solid var(--line); border-radius: 5px; padding: 6px 10px; font-size: 12px; cursor: pointer; font-weight: 500; }}
    .fbtn.active {{ background: var(--accent); border-color: var(--accent); color: var(--accent-contrast); }}
    #evSearch {{ background: var(--surface); color: var(--text); border: 1px solid var(--line); border-radius: 5px; padding: 7px 10px; font-size: 13px; min-width: 240px; margin-left: auto; }}
    .table-wrap {{ border: 1px solid var(--line); border-radius: 8px; background: var(--surface); overflow: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; min-width: 900px; }}
    th, td {{ padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
    th {{ background: var(--surface-2); color: var(--muted); font-size: 12px; font-weight: 500; white-space: nowrap; }}
    tbody tr:hover {{ background: var(--surface-2); }}
    tr:last-child td {{ border-bottom: 0; }}
    .cat-badge {{ display: inline-block; padding: 3px 8px; border-radius: 4px; background: var(--negative-bg); color: var(--negative); font-size: 11px; font-weight: 600; white-space: nowrap; }}
    .reason-txt {{ max-width: 480px; word-break: break-word; }}
    .shot-btn {{ padding: 0; border: 0; background: none; cursor: pointer; }}
    img.thumb {{ width: 140px; height: 80px; object-fit: cover; border-radius: 6px; border: 1px solid var(--line); display: block; }}
    .actions {{ white-space: nowrap; }}
    .btn-sm {{ background: var(--accent); color: var(--accent-contrast); border: 0; padding: 6px 11px; border-radius: 5px; font-size: 12px; font-weight: 600; cursor: pointer; margin-right: 8px; }}
    .mode-toggle {{ position: fixed; z-index: 20; right: 20px; bottom: 20px; display: flex; align-items: center; gap: 10px; min-height: 36px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface); color: var(--text); padding: 0 12px; font-size: 12px; cursor: pointer; }}
    dialog {{ width: min(1040px, 94vw); max-height: 90vh; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--text); padding: 0; }}
    dialog::backdrop {{ background: rgba(0, 0, 0, 0.58); }}
    .dlg-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 14px 18px; border-bottom: 1px solid var(--line); background: var(--surface-2); position: sticky; top: 0; }}
    .dlg-body {{ padding: 18px; overflow: auto; max-height: calc(90vh - 60px); }}
    .dlg-nav {{ display: flex; gap: 8px; align-items: center; }}
    .btn-outline {{ border: 1px solid var(--line); background: var(--surface); color: var(--text); border-radius: 5px; padding: 5px 10px; cursor: pointer; font-size: 12px; }}
    .dlg-shot {{ width: 100%; max-height: 460px; object-fit: contain; border: 1px solid var(--line); border-radius: 8px; background: #000; margin-bottom: 14px; }}
    pre.err-box {{ background: var(--surface-2); border: 1px solid var(--line); padding: 12px; border-radius: 6px; overflow: auto; font-size: 12px; max-height: 280px; white-space: pre-wrap; word-break: break-word; }}
    .cmd-row {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 10px 0 14px; }}
    .cmd-row code {{ background: var(--surface-2); padding: 6px 10px; border-radius: 5px; border: 1px solid var(--line); }}
  </style>
</head>
<body>
  <button type="button" class="mode-toggle" id="modeToggle" aria-pressed="false">Dark mode</button>
  <div class="top">
    <div><a href="../report.html">Pytest HTML Report</a> · <a href="../../index.html">All Runs Dashboard</a></div>
    <span class="muted">{html.escape(evidence_dir.parent.name)} · Build <code>{html.escape(build_version)}</code></span>
  </div>
  <h1>{html.escape(env_name.upper())} Failures ({len(enriched)})</h1>
  <div class="bar">
    {"".join(cat_buttons)}
    <span id="evShown" class="muted" style="font-size:12px">Showing {len(enriched)}</span>
    <input id="evSearch" type="search" placeholder="Filter by test name, module, cause..." />
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Test</th><th>Category</th><th>Why It Failed</th><th>Screenshot</th><th>Open</th></tr></thead>
      <tbody>{"".join(rows_html)}</tbody>
    </table>
  </div>

  <dialog id="inspectDlg">
    <div class="dlg-head">
      <div>
        <strong id="dlgTitle" style="font-size:15px"></strong>
        <div id="dlgMeta" class="muted" style="font-size:12px"></div>
      </div>
      <div class="dlg-nav">
        <button type="button" class="btn-outline" id="prevBtn">← Prev</button>
        <button type="button" class="btn-outline" id="nextBtn">Next →</button>
        <button type="button" class="btn-outline" id="closeDlg">Close</button>
      </div>
    </div>
    <div class="dlg-body" id="dlgBody"></div>
  </dialog>

  <script>
    const ITEMS = {data_json};
    const modeToggle = document.getElementById('modeToggle');
    let isDark = localStorage.getItem('reportDarkMode') === 'true' || (localStorage.getItem('reportDarkMode') === null && window.matchMedia('(prefers-color-scheme: dark)').matches);
    function applyTheme(dark) {{
      document.body.dataset.theme = dark ? 'dark' : 'light';
      modeToggle.setAttribute('aria-pressed', dark ? 'true' : 'false');
      modeToggle.textContent = dark ? 'Light mode' : 'Dark mode';
      localStorage.setItem('reportDarkMode', dark ? 'true' : 'false');
    }}
    applyTheme(isDark);
    modeToggle.addEventListener('click', () => applyTheme(document.body.dataset.theme !== 'dark'));

    let activeCat = 'all', activeQ = '';
    const rows = Array.from(document.querySelectorAll('.ev-row'));
    const shownEl = document.getElementById('evShown');
    function applyFilters() {{
      let shown = 0;
      for (const r of rows) {{
        const ok = (activeCat === 'all' || r.dataset.cat === activeCat) && (!activeQ || r.dataset.search.includes(activeQ));
        r.style.display = ok ? '' : 'none';
        if (ok) shown++;
      }}
      shownEl.textContent = 'Showing ' + shown + ' of ' + rows.length;
    }}
    document.querySelectorAll('.fbtn').forEach(b => b.addEventListener('click', () => {{
      document.querySelectorAll('.fbtn').forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      activeCat = b.dataset.cat;
      applyFilters();
    }}));
    document.getElementById('evSearch').addEventListener('input', (e) => {{
      activeQ = e.target.value.trim().toLowerCase();
      applyFilters();
    }});

    const dlg = document.getElementById('inspectDlg');
    let curIdx = 0;
    function esc(s) {{ return String(s || '').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c])); }}
    window.openInspect = function(idx) {{
      curIdx = idx;
      const it = ITEMS[idx];
      if (!it) return;
      document.getElementById('dlgTitle').textContent = it.test_name;
      document.getElementById('dlgMeta').textContent = it.module + ' · ' + it.category + ' · ' + it.timestamp;
      let body = '';
      if (it.has_shot) {{
        body += '<a href="' + esc(it.folder) + '/screenshot.png" target="_blank"><img class="dlg-shot" src="' + esc(it.folder) + '/screenshot.png" alt="Screenshot" /></a>';
      }}
      if (it.has_trace) {{
        body += '<div class="cmd-row"><strong>Trace Replay:</strong> <code>' + esc(it.trace_cmd) + '</code> <button type="button" class="btn-outline" onclick="navigator.clipboard.writeText(ITEMS[' + idx + '].trace_cmd)">Copy cmd</button> <a href="' + esc(it.folder) + '/trace.zip">Download trace.zip</a></div>';
      }}
      if (it.page_url) {{
        body += '<p><strong>Page URL:</strong> <code>' + esc(it.page_url) + '</code></p>';
      }}
      if (it.console_errors && it.console_errors.length) {{
        body += '<h4>Console Errors (' + it.console_errors.length + ')</h4><pre class="err-box">' + esc(it.console_errors.join('\\n')) + '</pre>';
      }}
      if (it.failed_requests && it.failed_requests.length) {{
        body += '<h4>Failed Requests (' + it.failed_requests.length + ')</h4><pre class="err-box">' + esc(it.failed_requests.join('\\n')) + '</pre>';
      }}
      body += '<h4>Failure Traceback</h4><pre class="err-box">' + esc(it.error || 'No traceback recorded.') + '</pre>';
      if (it.visible_text) {{
        body += '<details><summary style="cursor:pointer;font-weight:600;margin:8px 0">Visible Page Text Snapshot</summary><pre class="err-box">' + esc(it.visible_text) + '</pre></details>';
      }}
      document.getElementById('dlgBody').innerHTML = body;
      if (!dlg.open) dlg.showModal();
    }};
    document.getElementById('closeDlg').addEventListener('click', () => dlg.close());
    document.getElementById('prevBtn').addEventListener('click', () => openInspect((curIdx - 1 + ITEMS.length) % ITEMS.length));
    document.getElementById('nextBtn').addEventListener('click', () => openInspect((curIdx + 1) % ITEMS.length));
    dlg.addEventListener('click', (e) => {{ if (e.target === dlg) dlg.close(); }});
  </script>
</body>
</html>"""
    (evidence_dir / "index.html").write_text(doc, encoding="utf-8")


def _load_run_meta(folder: str) -> dict:
    p = REPORTS_DIR / folder / "run_meta.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _pass_rate(h: dict) -> int:
    denom = max(1, (h.get("passed", 0) + h.get("failed", 0)))
    return round((h.get("passed", 0) / denom) * 100)


def _status_info(h: dict) -> tuple[str, str, str]:
    failed = h.get("failed", 0)
    xfail = h.get("xfail", 0)
    if failed > 0:
        return ("failed", "bad", "Needs review")
    if xfail > 0:
        return ("known-defects", "warn", "Known defects")
    return ("passed", "ok", "Clean pass")


def _sparkline_svg(runs: list[dict]) -> str:
    pts_runs = runs[-16:]
    if len(pts_runs) < 2:
        return ""
    w, h_px, pad = 180, 34, 4
    rates = [_pass_rate(r) for r in pts_runs]
    coords = []
    for i, rate in enumerate(rates):
        x = pad + (i * (w - 2 * pad)) / (len(rates) - 1)
        y = pad + ((100 - rate) / 100) * (h_px - 2 * pad)
        coords.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg width="{w}" height="{h_px}" viewBox="0 0 {w} {h_px}" aria-label="Recent pass rate trend" '
        f'style="vertical-align:middle">'
        f'<polyline fill="none" stroke="var(--accent)" stroke-width="2" points="{" ".join(coords)}" />'
        f"</svg>"
    )


def rebuild_history_dashboard() -> None:
    history = load_history()
    ordered = list(reversed(history))

    # Latest run per environment
    latest_by_env: dict[str, dict] = {}
    for h in ordered:
        env = h.get("env", "unknown")
        if env not in latest_by_env:
            latest_by_env[env] = h

    # Build env cards
    cards_html = []
    run_details_map: dict[str, dict] = {}

    for h in ordered:
        folder = h["folder"]
        meta = _load_run_meta(folder)
        run_details_map[folder] = {
            "folder": folder,
            "env": h.get("env", ""),
            "timestamp": h.get("timestamp", ""),
            "build_version": h.get("build_version", "unknown"),
            "run_type": h.get("run_type") or meta.get("run_type") or "full",
            "passed": h.get("passed", 0),
            "failed": h.get("failed", 0),
            "xfail": h.get("xfail", 0),
            "xpass": h.get("xpass", 0),
            "blocked": h.get("blocked", 0),
            "skipped": h.get("skipped", 0),
            "total": h.get("total", 0),
            "duration": fmt_duration(h.get("duration_sec", 0)),
            "modules": meta.get("modules", []),
            "new_failures": h.get("new_failures") or meta.get("new_failures") or [],
            "fixed_failures": h.get("fixed_failures") or meta.get("fixed_failures") or [],
        }

    for env, h in latest_by_env.items():
        folder = h["folder"]
        meta = _load_run_meta(folder)
        _, badge_cls, badge_lbl = _status_info(h)
        rate = _pass_rate(h)
        run_type = (h.get("run_type") or meta.get("run_type") or "full").title()
        cats = h.get("failure_categories") or meta.get("failure_categories") or {}
        cat_pills = " ".join(
            f'<span class="pill-err">{html.escape(k)}: <strong>{v}</strong></span>'
            for k, v in sorted(cats.items(), key=lambda x: (-x[1], x[0]))
        )
        total = max(1, h.get("total", 0))
        p_pct = (h.get("passed", 0) / total) * 100
        f_pct = (h.get("failed", 0) / total) * 100
        x_pct = (h.get("xfail", 0) / total) * 100
        s_pct = max(0.0, 100.0 - p_pct - f_pct - x_pct)

        ev_btn = (
            f'<a class="btn btn-primary" href="./{html.escape(folder)}/evidence/index.html" target="_blank">View failures ({h["failed"]})</a>'
            if h.get("has_evidence")
            else ""
        )

        modules = meta.get("modules", [])
        mod_rows = []
        not_clean = 0
        for m in modules:
            if m.get("failed", 0) > 0:
                not_clean += 1
                m_badge = f'<span class="badge bad">{m["failed"]} fail</span>'
            elif m.get("xfail", 0) > 0:
                not_clean += 1
                m_badge = f'<span class="badge warn">{m["xfail"]} XFail</span>'
            elif m.get("skipped", 0) == m.get("total", 0) and m.get("total", 0) > 0:
                m_badge = '<span class="badge muted-badge">skipped</span>'
            else:
                m_badge = '<span class="badge ok">clean pass</span>'
            mod_rows.append(
                f'<tr><td><code>{html.escape(m["module"])}</code></td><td>{m_badge}</td>'
                f'<td>{m["passed"]}/{m["total"]} clean</td><td class="muted">{fmt_duration(m.get("duration", 0))}</td></tr>'
            )

        mod_details = (
            f'<details class="mod-inline"><summary>Module breakdown ({len(modules)}) · {not_clean} not clean</summary>'
            f'<table><thead><tr><th>Module</th><th>Status</th><th>Clean/Total</th><th>Time</th></tr></thead>'
            f'<tbody>{"".join(mod_rows)}</tbody></table></details>'
            if modules
            else ""
        )

        cards_html.append(
            f"""<div class="card env-card">
              <div class="env-head">
                <h3 class="env-title">
                  <span class="env">{html.escape(env.upper())}</span>
                  <span>{html.escape(run_type)} Suite</span>
                </h3>
                <span class="badge {badge_cls}">{badge_lbl} · {rate}%</span>
              </div>
              <p class="run-meta">Build <code>{html.escape(h.get('build_version', 'unknown'))}</code> · {html.escape(h['timestamp'])} · {fmt_duration(h.get('duration_sec', 0))}</p>
              <div class="bar-stack" title="Passed / Failed / XFail / Skipped">
                <span style="width:{p_pct:.1f}%;background:var(--positive)"></span>
                <span style="width:{f_pct:.1f}%;background:var(--negative)"></span>
                <span style="width:{x_pct:.1f}%;background:var(--warning)"></span>
                <span style="width:{s_pct:.1f}%;background:var(--line)"></span>
              </div>
              <div class="outcome-list">
                <span><strong>{h['passed']}</strong> passed</span>
                <span><strong>{h['failed']}</strong> failed</span>
                <span><strong>{h['xfail']}</strong> XFail</span>
                <span><strong>{h.get('xpass', 0)}</strong> XPass</span>
                <span><strong>{h.get('blocked', 0)}</strong> blocked</span>
                <span><strong>{h['skipped']}</strong> skipped</span>
                <span><strong>{h['total']}</strong> total</span>
              </div>
              {f'<div class="class-row">{cat_pills}</div>' if cat_pills else ''}
              <div class="card-actions">
                {ev_btn}
                <a class="btn" href="./{html.escape(folder)}/report.html" target="_blank">Pytest report</a>
                <button type="button" class="btn" onclick="openSummary('{html.escape(folder)}')">Summary &amp; Diff</button>
                <a class="text-link" href="./{html.escape(folder)}/RUN-SUMMARY.md" target="_blank">Markdown</a>
              </div>
              {mod_details}
            </div>"""
        )

    # Build history table rows with delta vs previous run on same env
    prev_by_env: dict[str, dict] = {}
    delta_by_folder: dict[str, str] = {}
    for h in history:
        env = h.get("env", "unknown")
        prev = prev_by_env.get(env)
        if prev:
            dp = h.get("passed", 0) - prev.get("passed", 0)
            df = h.get("failed", 0) - prev.get("failed", 0)
            p_cls = "txt-ok" if dp > 0 else ("txt-bad" if dp < 0 else "muted")
            f_cls = "txt-ok" if df < 0 else ("txt-bad" if df > 0 else "muted")
            delta_by_folder[h["folder"]] = (
                f'<span class="{p_cls}">{dp:+d} pass</span> · <span class="{f_cls}">{df:+d} fail</span>'
            )
        else:
            delta_by_folder[h["folder"]] = '<span class="muted">—</span>'
        prev_by_env[env] = h

    table_rows = []
    for h in ordered:
        folder = h["folder"]
        env = h.get("env", "unknown")
        meta = _load_run_meta(folder)
        run_type = h.get("run_type") or meta.get("run_type") or "full"
        status_key, badge_cls, badge_lbl = _status_info(h)
        rate = _pass_rate(h)
        rate_cls = "rate-ok" if rate >= 90 else ("rate-warn" if rate >= 70 else "rate-bad")
        cats = h.get("failure_categories") or meta.get("failure_categories") or {}
        cat_pills = " ".join(
            f'<span class="pill-err">{html.escape(k)}: <strong>{v}</strong></span>'
            for k, v in sorted(cats.items(), key=lambda x: (-x[1], x[0]))
        )
        ev_link = (
            f'<a href="./{html.escape(folder)}/evidence/index.html" target="_blank"><strong>Failures ({h["failed"]})</strong></a>'
            if h.get("has_evidence")
            else '<span class="muted" style="margin-right:8px">—</span>'
        )
        search_txt = f"{h['timestamp']} {env} {h.get('build_version', '')} {run_type} {folder}".lower()
        table_rows.append(
            f"""<tr class="run-row" data-folder="{html.escape(folder)}" data-report="./{html.escape(folder)}/report.html" data-env="{html.escape(env)}" data-type="{html.escape(run_type)}" data-status="{status_key}" data-search="{html.escape(search_txt)}">
              <td><input type="checkbox" class="row-chk" value="{html.escape(folder)}" aria-label="Select {html.escape(folder)}" /></td>
              <td><code>{html.escape(h['timestamp'])}</code></td>
              <td><span class="env">{html.escape(env.upper())}</span> <span class="tag">{html.escape(run_type.title())}</span></td>
              <td><code>{html.escape(h.get('build_version', 'unknown'))}</code></td>
              <td>
                <span class="badge {badge_cls}">{badge_lbl}</span>
                <span class="{rate_cls}" style="margin-left:6px;font-weight:700">{rate}%</span>
                <span class="muted" style="font-size:12px">({h['passed']}/{h['total']} passed, {h['xfail']} XFail, {h.get('blocked', 0)} blocked, {h['skipped']} skipped)</span>
                {f'<div style="margin-top:4px">{cat_pills}</div>' if cat_pills else ''}
              </td>
              <td>{delta_by_folder.get(folder, '<span class="muted">—</span>')}</td>
              <td><code>{fmt_duration(h.get('duration_sec', 0))}</code></td>
              <td class="actions">
                {ev_link}
                <a href="./{html.escape(folder)}/report.html" target="_blank">Report</a>
                <a href="javascript:void(0)" onclick="openSummary('{html.escape(folder)}')">Summary</a>
                <button type="button" class="del-btn" data-folder="{html.escape(folder)}">Delete</button>
              </td>
            </tr>"""
        )

    envs_present = sorted({h.get("env", "unknown") for h in history})
    env_options = "".join(f'<option value="{html.escape(e)}">{html.escape(e.upper())}</option>' for e in envs_present)
    spark_svg = _sparkline_svg(history)
    details_json = json.dumps(run_details_map).replace("</", "<\\/")

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>CEP v2 Python — Test Reports</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      --page: #f5f6f3; --surface: #ffffff; --surface-2: #eef1ed; --text: #252b27;
      --muted: #626c65; --line: #dce1dc; --accent: #456c52; --accent-contrast: #ffffff;
      --positive: #2e6441; --positive-bg: #edf4ee; --negative: #9d453d; --negative-bg: #f7efed;
      --warning: #805e20; --warning-bg: #f6f1e5; --radius: 8px;
      max-width: 1440px; margin: 0 auto; padding: 32px; background: var(--page); color: var(--text);
      font: 14px/1.5 "Segoe UI", Arial, sans-serif;
    }}
    body[data-theme="dark"] {{
      --page: #1c201e; --surface: #252a27; --surface-2: #303632; --text: #e7ebe8;
      --muted: #b7c0ba; --line: #414944; --accent: #a4c1ab; --accent-contrast: #1c201e;
      --positive: #a4c9ac; --positive-bg: #303b33; --negative: #e0aaa2; --negative-bg: #403230;
      --warning: #d9c18a; --warning-bg: #3b372c;
    }}
    body, button, input, select {{ font-family: "Segoe UI", Arial, sans-serif; }}
    h1, h2, h3, p {{ margin-top: 0; }}
    a {{ color: inherit; }}
    .page-header {{ display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 28px; }}
    h1 {{ margin-bottom: 4px; font-size: 28px; font-weight: 600; }}
    p.sub {{ display: flex; flex-wrap: wrap; gap: 8px 16px; margin-bottom: 0; color: var(--muted); font-size: 13px; }}
    .trend-box {{ display: flex; align-items: center; gap: 10px; padding: 8px 12px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); font-size: 12px; color: var(--muted); }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 440px), 1fr)); gap: 16px; margin-bottom: 32px; }}
    .card, .table-wrap {{ min-width: 0; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); }}
    .card {{ padding: 20px; }}
    .env-head {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 8px; }}
    .env-title {{ display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin: 0; font-size: 15px; font-weight: 500; }}
    .env {{ border-radius: 4px; background: var(--surface-2); color: var(--text); padding: 3px 7px; font-size: 11px; font-weight: 600; }}
    .run-meta {{ margin: 0 0 10px; color: var(--muted); font-size: 13px; }}
    code {{ color: var(--text); font-family: Consolas, "Courier New", monospace; font-size: 12px; }}
    .bar-stack {{ display: flex; height: 6px; border-radius: 999px; overflow: hidden; margin-bottom: 12px; background: var(--surface-2); }}
    .outcome-list {{ display: flex; flex-wrap: wrap; gap: 8px 20px; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); padding: 12px 0; }}
    .outcome-list span {{ display: inline-flex; gap: 5px; align-items: baseline; color: var(--muted); }}
    .outcome-list strong {{ color: var(--text); font-size: 15px; font-weight: 600; }}
    .badge, .tag {{ display: inline-flex; align-items: center; border-radius: 4px; padding: 3px 7px; font-size: 11px; font-weight: 500; white-space: nowrap; }}
    .badge.ok {{ background: var(--positive-bg); color: var(--positive); }}
    .badge.bad {{ background: var(--negative-bg); color: var(--negative); }}
    .badge.warn {{ background: var(--warning-bg); color: var(--warning); }}
    .tag, .muted-badge {{ background: var(--surface-2); color: var(--muted); }}
    .class-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }}
    .pill-err {{ display: inline-flex; gap: 4px; padding: 3px 7px; border-radius: 4px; background: var(--surface-2); color: var(--muted); font-size: 11px; }}
    .card-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-top: 16px; }}
    .btn {{ display: inline-flex; align-items: center; min-height: 34px; padding: 6px 11px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface); color: var(--text); font-size: 13px; font-weight: 500; text-decoration: none; cursor: pointer; }}
    .btn-primary {{ border-color: var(--accent); background: var(--accent); color: var(--accent-contrast); }}
    .text-link {{ color: var(--muted); font-size: 13px; text-decoration: none; }}
    .mod-inline {{ margin-top: 16px; border-top: 1px solid var(--line); padding-top: 12px; }}
    .mod-inline summary {{ font-weight: 500; cursor: pointer; }}
    .mod-inline table {{ margin-top: 8px; }}
    h2 {{ margin: 0 0 12px; font-size: 20px; font-weight: 600; }}
    .filters {{ display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin-bottom: 12px; padding: 12px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); }}
    .filter-field {{ display: grid; gap: 4px; min-width: 132px; color: var(--muted); font-size: 12px; }}
    .filter-field select, #searchBox {{ height: 36px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface); color: var(--text); padding: 0 9px; }}
    .search-field {{ display: grid; margin-left: auto; }}
    #searchBox {{ width: 220px; }}
    .visible-count {{ color: var(--muted); font-size: 12px; white-space: nowrap; }}
    .del-bulk, .del-btn {{ border: 1px solid var(--line); border-radius: 5px; background: var(--surface); color: var(--text); padding: 6px 9px; cursor: pointer; }}
    .del-bulk:disabled {{ opacity: 0.5; cursor: not-allowed; }}
    [hidden] {{ display: none !important; }}
    .table-wrap {{ overflow: auto; }}
    table {{ width: 100%; border-collapse: collapse; background: var(--surface); font-size: 13px; }}
    .table-wrap table {{ min-width: 1020px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
    th {{ background: var(--surface-2); color: var(--muted); font-size: 12px; font-weight: 500; white-space: nowrap; }}
    tbody tr.run-row {{ cursor: pointer; }}
    tbody tr:hover {{ background: var(--surface-2); }}
    tr:last-child td {{ border-bottom: 0; }}
    .actions {{ white-space: nowrap; }}
    .actions a {{ margin-right: 8px; color: var(--accent); font-weight: 500; text-decoration: none; }}
    .del-btn {{ padding: 3px 7px; font-size: 12px; }}
    .rate-ok, .txt-ok {{ color: var(--positive); }}
    .rate-warn, .txt-warn {{ color: var(--warning); }}
    .rate-bad, .txt-bad {{ color: var(--negative); }}
    .mode-toggle {{ position: fixed; z-index: 20; right: 20px; bottom: 20px; display: flex; align-items: center; gap: 10px; min-height: 36px; border: 1px solid var(--line); border-radius: 5px; background: var(--surface); color: var(--text); padding: 0 12px; font-size: 12px; cursor: pointer; }}
    dialog {{ width: min(880px, 94vw); max-height: 88vh; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); color: var(--text); padding: 0; }}
    dialog::backdrop {{ background: rgba(0,0,0,0.55); }}
    .dlg-head {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 18px; background: var(--surface-2); border-bottom: 1px solid var(--line); }}
    .dlg-body {{ padding: 18px; overflow: auto; max-height: calc(88vh - 60px); }}
  </style>
</head>
<body>
  <button type="button" class="mode-toggle" id="modeToggle" aria-pressed="false">Dark mode</button>
  <header class="page-header">
    <div>
      <h1>CEP v2 Python — Test reports</h1>
      <p class="sub"><span>{len(history)} archived runs</span><span id="modeHint" class="muted"></span><a href="./ui.html" style="color:var(--accent);font-weight:600;text-decoration:none">Open UI Mode ↗</a></p>
    </div>
    {f'<div class="trend-box"><span>Pass-rate trend</span>{spark_svg}</div>' if spark_svg else ''}
  </header>

  <div class="cards">{"".join(cards_html) if cards_html else '<div class="card">No test runs recorded yet.</div>'}</div>

  <h2>Run history</h2>
  <div class="filters">
    <label class="filter-field">Server
      <select id="filterEnv"><option value="all">All servers</option>{env_options}</select>
    </label>
    <label class="filter-field">Run type
      <select id="filterType"><option value="all">All types</option><option value="full">Full suite</option><option value="targeted">Targeted</option><option value="rerun">Rerun</option></select>
    </label>
    <label class="filter-field">Result
      <select id="filterStatus"><option value="all">All results</option><option value="failed">Needs review</option><option value="known-defects">Known defects</option><option value="passed">Clean pass</option></select>
    </label>
    <label class="search-field">
      <input id="searchBox" type="search" placeholder="Search runs..." />
    </label>
    <span id="visibleCount" class="visible-count">Showing {len(ordered)} of {len(ordered)}</span>
    <button type="button" id="deleteSelectedBtn" class="del-bulk" disabled hidden>Delete selected</button>
  </div>

  <div class="table-wrap" role="region" aria-label="Archived runs" tabindex="0">
    <table>
      <thead><tr><th><input type="checkbox" id="selectAllVisible" /></th><th>When</th><th>Server / scope</th><th>Build</th><th>Result</th><th>Change</th><th>Duration</th><th>Open</th></tr></thead>
      <tbody id="runsBody">{"".join(table_rows) if table_rows else '<tr><td colspan="8">No runs recorded yet.</td></tr>'}</tbody>
    </table>
  </div>

  <dialog id="summaryDlg">
    <div class="dlg-head">
      <strong id="sumTitle">Run Summary</strong>
      <button type="button" class="btn" onclick="document.getElementById('summaryDlg').close()">Close</button>
    </div>
    <div class="dlg-body" id="sumBody"></div>
  </dialog>

  <script>
    const RUN_DETAILS = {details_json};
    const modeToggle = document.getElementById('modeToggle');
    let isDark = localStorage.getItem('reportDarkMode') === 'true' || (localStorage.getItem('reportDarkMode') === null && window.matchMedia('(prefers-color-scheme: dark)').matches);
    function setDarkMode(enabled) {{
      document.body.dataset.theme = enabled ? 'dark' : 'light';
      modeToggle.setAttribute('aria-pressed', enabled ? 'true' : 'false');
      modeToggle.textContent = enabled ? 'Light mode' : 'Dark mode';
      localStorage.setItem('reportDarkMode', enabled ? 'true' : 'false');
    }}
    setDarkMode(isDark);
    modeToggle.addEventListener('click', () => setDarkMode(document.body.dataset.theme !== 'dark'));

    const state = {{ env: 'all', type: 'all', status: 'all', q: '' }};
    const rows = Array.from(document.querySelectorAll('#runsBody tr.run-row'));
    const countEl = document.getElementById('visibleCount');
    const searchEl = document.getElementById('searchBox');
    const selectAllEl = document.getElementById('selectAllVisible');
    const deleteSelectedBtn = document.getElementById('deleteSelectedBtn');
    const isServerMode = window.location.protocol === 'http:' || window.location.protocol === 'https:';
    document.getElementById('modeHint').textContent = isServerMode ? 'Live mode · deletion enabled' : 'Static file · run "python run_suite.py serve" for deletion';

    rows.forEach(row => {{
      row.tabIndex = 0;
      row.addEventListener('click', (e) => {{
        if (e.target.closest('a, button, input, select, label')) return;
        window.open(row.dataset.report, '_blank', 'noopener');
      }});
      row.addEventListener('keydown', (e) => {{
        if (e.key === 'Enter' && e.target === row) window.open(row.dataset.report, '_blank', 'noopener');
      }});
    }});

    function updateBulkButton() {{
      const checked = document.querySelectorAll('.row-chk:checked').length;
      deleteSelectedBtn.disabled = checked === 0;
      deleteSelectedBtn.hidden = checked === 0;
      deleteSelectedBtn.textContent = checked === 1 ? 'Delete selected run' : 'Delete selected (' + checked + ')';
    }}

    function applyFilters() {{
      let shown = 0;
      for (const row of rows) {{
        const show = (state.env === 'all' || row.dataset.env === state.env)
          && (state.type === 'all' || row.dataset.type === state.type)
          && (state.status === 'all' || row.dataset.status === state.status)
          && (!state.q || (row.dataset.search || '').includes(state.q));
        row.style.display = show ? '' : 'none';
        if (!show) {{ const cb = row.querySelector('.row-chk'); if (cb) cb.checked = false; }}
        else shown++;
      }}
      selectAllEl.checked = false;
      countEl.textContent = 'Showing ' + shown + ' of ' + rows.length;
      updateBulkButton();
    }}

    [['filterEnv', 'env'], ['filterType', 'type'], ['filterStatus', 'status']].forEach(([id, key]) => {{
      document.getElementById(id).addEventListener('change', (e) => {{ state[key] = e.target.value; applyFilters(); }});
    }});
    searchEl.addEventListener('input', () => {{ state.q = searchEl.value.trim().toLowerCase(); applyFilters(); }});
    selectAllEl.addEventListener('change', () => {{
      rows.forEach(r => {{ if (r.style.display !== 'none') r.querySelector('.row-chk').checked = selectAllEl.checked; }});
      updateBulkButton();
    }});
    document.querySelectorAll('.row-chk').forEach(cb => cb.addEventListener('change', updateBulkButton));

    async function deleteFolders(folders) {{
      if (!folders.length) return;
      if (!isServerMode) {{ alert('Start dashboard server with: python run_suite.py serve'); return; }}
      const label = folders.length === 1 ? folders[0] : folders.length + ' archived report folders';
      if (!confirm('Permanently delete ' + label + '?')) return;
      const res = await fetch('/api/delete-runs', {{
        method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ folders }})
      }});
      if (res.ok) location.reload();
      else alert('Delete failed');
    }}
    document.querySelectorAll('.del-btn').forEach(b => b.addEventListener('click', () => deleteFolders([b.dataset.folder])));
    deleteSelectedBtn.addEventListener('click', () => deleteFolders(Array.from(document.querySelectorAll('.row-chk:checked')).map(c => c.value)));

    function esc(s) {{ return String(s || '').replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c])); }}
    window.openSummary = function(folder) {{
      const d = RUN_DETAILS[folder];
      if (!d) return;
      document.getElementById('sumTitle').textContent = d.env.toUpperCase() + ' — ' + d.folder;
      let htmlOut = '<p class="run-meta">Build <code>' + esc(d.build_version) + '</code> · ' + esc(d.timestamp) + ' · ' + esc(d.duration) + '</p>';
      htmlOut += '<div class="outcome-list" style="margin-bottom:14px"><span><strong>' + d.passed + '</strong> passed</span><span><strong>' + d.failed + '</strong> failed</span><span><strong>' + d.xfail + '</strong> XFail</span><span><strong>' + d.skipped + '</strong> skipped</span><span><strong>' + d.total + '</strong> total</span></div>';
      if (d.new_failures && d.new_failures.length) {{
        htmlOut += '<h4>New Failures (' + d.new_failures.length + ')</h4><p><code>' + d.new_failures.map(esc).join('</code>, <code>') + '</code></p>';
      }}
      if (d.fixed_failures && d.fixed_failures.length) {{
        htmlOut += '<h4>Recovered / Fixed (' + d.fixed_failures.length + ')</h4><p><code>' + d.fixed_failures.map(esc).join('</code>, <code>') + '</code></p>';
      }}
      if (d.modules && d.modules.length) {{
        htmlOut += '<h4>Module Breakdown</h4><table><thead><tr><th>Module</th><th>Passed</th><th>Failed</th><th>Skipped</th><th>Time</th></tr></thead><tbody>' +
          d.modules.map(m => '<tr><td><code>' + esc(m.module) + '</code></td><td class="txt-ok">' + m.passed + '</td><td class="' + (m.failed ? 'txt-bad' : 'muted') + '">' + m.failed + '</td><td>' + m.skipped + '</td><td>' + m.duration + 's</td></tr>').join('') +
          '</tbody></table>';
      }}
      document.getElementById('sumBody').innerHTML = htmlOut;
      document.getElementById('summaryDlg').showModal();
    }};
  </script>
</body>
</html>"""
    (REPORTS_DIR / "index.html").write_text(doc, encoding="utf-8")
