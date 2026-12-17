# How to Run — CEP v2 Desktop Automation

## 1. First-Time Machine Setup

1. Ensure **Python 3.12+** and **Tata ClassEdge School.exe** (`%LOCALAPPDATA%\Programs\tceclient\Tata ClassEdge School.exe`) are installed.
2. Open PowerShell in `d:\Projects\cep-v2-python-automation`:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Verify test discovery:
   ```powershell
   pytest --collect-only -q
   ```

---

## 2. Running the Suite

`run_suite.py` automatically switches `.env` and `C:\Users\Public\tce_settings.json` to the selected server, runs Pytest, and writes a self-contained HTML report to `reports/<timestamp>_<env>/report.html`.

```powershell
# Full suite on QA
python run_suite.py qa

# Full suite on Ultra
python run_suite.py ultra

# Full suite on Localhost (Plan Mode tests auto-skip)
python run_suite.py localhost
```

### Targeted Runs

```powershell
# Single module
python run_suite.py qa tests/test_01_without_login.py

# Multiple modules
python run_suite.py ultra tests/test_01_without_login.py tests/test_03_guest_whiteboard.py

# Single test by keyword
python run_suite.py qa tests/test_03_guest_whiteboard.py -k test_st_wlb_02

# Rerun only failed tests from the last run
python run_suite.py qa --failed

# Include extended 4-minute session timeout tests
$env:RUN_LONG_TIMEOUT_TESTS="1"; python run_suite.py qa tests/test_02_sign_in_and_session.py
```

---

## 3. Switching Environment Only

```powershell
python utils/env_switcher.py qa
python utils/env_switcher.py ultra
python utils/env_switcher.py localhost
```

---

## 4. UI Mode (Visual Test Runner — Easiest)

Double-click **`OPEN-UI.cmd`** in the project root, or run:
```powershell
.\.venv\Scripts\python.exe run_suite.py ui
```
This opens the **UI Mode** in your browser (`http://127.0.0.1:8765/ui.html`):
1. **Pick a server** (`QA`, `ULTRA`, or `Localhost`) in the top bar.
2. **Run tests:** Click **▶** on any individual test or module in the left tree, check multiple tests and click **Run Selected**, or click **Run All** / **Rerun Failed**.
3. **Inspect & Troubleshoot:** Click any test in the tree to open **Test Inspector**, see **"What went wrong"** in plain English, view the failure screenshot, copy the error, or click **Open Playwright Trace** to replay the test step-by-step.
4. **Diagnose Setup:** Click **Diagnose Setup** in the top bar to verify `Tata ClassEdge School.exe`, `tce_settings.json`, `.env`, and Playwright.

---

## 5. Viewing & Managing Reports

- **All-Runs History Dashboard (Recommended):** Double-click **`OPEN-DASHBOARD.cmd`** (or run `.\.venv\Scripts\python.exe run_suite.py serve`) and open `http://127.0.0.1:8765/index.html`. Includes Light/Dark mode, pass-rate trend chart, module breakdowns, build-to-build diff, and single/bulk **Delete**.
- **Single-Run HTML Report:** Open `reports/<timestamp>_<env>/report.html` (or double-click `OPEN-REPORT.cmd` inside that folder).
- **Failure Evidence:** Open `reports/<timestamp>_<env>/evidence/index.html` (or double-click `OPEN-EVIDENCE.cmd`) for categorized failures, screenshots, `trace.zip`, console errors, and failed network requests.
- **Latest Markdown Summary:** `reports/LATEST-QA-RUN-REPORT.md` / `LATEST-ULTRA-RUN-REPORT.md`.

---

## 6. Troubleshooting

| Issue | Fix |
|---|---|
| **UI Mode / Dashboard shows 404 or old page** | An older `run_suite.py serve` window is still open. Close old terminal windows, or let the new server pick the next free port printed in the console (`http://127.0.0.1:8766/ui.html`). |
| **App fails to launch / wrong server URL** | Click **Diagnose Setup** in UI Mode, or run `python utils/env_switcher.py <qa\|ultra\|localhost>` to sync `.env` and `C:\Users\Public\tce_settings.json`. |
| **How to replay a failed test step-by-step** | Open the test in **UI Mode → Test Inspector** and click **Open Playwright Trace**, or copy the `playwright show-trace ...` command from `evidence/index.html`. |
| **Rerun only the tests that failed** | Click **↻ Rerun Failed** in UI Mode, or run `.\.venv\Scripts\python.exe run_suite.py <env> --failed`. |

---

## 7. Execution & Retry Policy

- **Single-Worker Execution Only:** Parallel execution (`pytest -n`) is explicitly blocked because all tests share `C:\Users\Public\tce_settings.json`, the Electron desktop process (`Tata ClassEdge School.exe`), and server-side teacher state (`scratchBoard`).
- **Conservative Retry Policy:** Automatic blind test retries (`pytest-rerunfailures`) are intentionally **not** enabled so intermittent application defects are not masked. Only Electron startup uses bounded launch retries (`MAX_LAUNCH_ATTEMPTS = 3` in `utils/app_launcher.py`). Use `python run_suite.py <env> --failed` for targeted reruns after inspecting failure evidence.
- **Markers:** Use `@pytest.mark.xfail_bug(reason="...")` (or `@pytest.mark.xfail`) for known product defects, and `@pytest.mark.blocked(reason="...")` (or `@pytest.mark.skip(reason="BLOCKED: ...")`) for blocked tests. Both are reported separately from `passed` and `failed` in `RUN-SUMMARY.md` and `reports/index.html`.
