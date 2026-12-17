# CEP v2 Desktop Automation Suite

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square&logo=python&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Electron-2EAD33?style=flat-square&logo=playwright&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-HTML_Reports-0A9EDC?style=flat-square&logo=pytest&logoColor=white)

Automated end-to-end desktop test suite for **Tata ClassEdge School** (`Tata ClassEdge School.exe`), built with **Python**, **Playwright**, and **Pytest**.

---

## Contents

- [Key Capabilities](#key-capabilities)
- [Prerequisites & Setup](#prerequisites--setup)
- [Running Tests](#running-tests)
- [Environments](#environments)
- [Project Structure](#project-structure)
- [Writing Tests](#writing-tests)
- [Reports & Diagnostics](#reports--diagnostics)
- [Troubleshooting](#troubleshooting)

---

## Key Capabilities

- **Direct Electron Automation:** Launches and drives `Tata ClassEdge School.exe` directly through Playwright's built-in Electron channel.
- **Multi-Environment Execution:** Supports `qa`, `ultra`, and `localhost` with automatic synchronization of `.env` and `C:\Users\Public\tce_settings.json`.
- **Modular Test Architecture:** Organized into 17 independent module suites (`tests/test_00_setup.py` through `tests/test_16_session_continuous.py`) backed by shared fixtures and UI helpers.
- **Built-In Reporting:** Generates self-contained HTML execution reports and captures automatic PNG screenshots on test failure.

---

## Prerequisites & Setup

- **OS:** Windows 10 / 11
- **Python:** 3.12+
- **Desktop Client:** `Tata ClassEdge School.exe` installed under `%LOCALAPPDATA%\Programs\tceclient\`

```powershell
# Clone / open project folder
cd d:\Projects\cep-v2-python-automation

# Create and activate virtual environment (first-time setup)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

---

## Running Tests

### Verify Test Discovery

```powershell
pytest --collect-only -q
```

### Run Full Suite by Environment

```powershell
python run_suite.py qa
python run_suite.py ultra
python run_suite.py localhost
```

### Targeted Execution

```powershell
# Single module
python run_suite.py ultra tests/test_01_without_login.py

# Multiple modules
python run_suite.py ultra tests/test_01_without_login.py tests/test_03_guest_whiteboard.py

# Filter by test name
python run_suite.py qa tests/test_03_guest_whiteboard.py -k test_st_wlb_02

# Enable extended 4-minute session timeout tests
$env:RUN_LONG_TIMEOUT_TESTS="1"; python run_suite.py qa tests/test_02_sign_in_and_session.py
```

---

## Environments

`run_suite.py` automatically switches the active `.env` file and updates `C:\Users\Public\tce_settings.json` before launching the client.

| Environment | Target URL | School | Plan Mode | Action Island |
|---|---|---|:-:|:-:|:-:|
| `qa` | `https://ce-qa-school.devstudi.com/teach/` | Velammal School | Supported | Supported |
| `ultra` | `http://172.18.2.85/teach/` | C P Goenka International School | Supported | Not Supported |
| `localhost` | `http://localhost:4200/` | Local Dev Server | Auto-skipped | Supported |

Switch environment manually without running tests:

```powershell
python utils/env_switcher.py qa
```

---

## Project Structure

```text
cep-v2-python-automation/
├── config/
│   ├── class_map.py            # Server-specific Class, Subject & Topic mappings
│   └── test_data.py            # Credential loader & test asset paths
├── docs/                       # Run guide, reference doc & test-case Excel workbooks
├── fixtures/assets/            # Sample PNG, PDF & TXT files for upload scenarios
├── pages/
│   └── client_helper.py        # Shared UI actions (Auth, Whiteboard, Curriculum, Playlist)
├── reports/                    # Timestamped HTML reports & failure screenshots
├── tests/                      # 17 module test files (test_00 .. test_16)
├── utils/
│   ├── app_launcher.py         # Electron launch, window discovery & process teardown
│   └── env_switcher.py         # Syncs .env and C:\Users\Public\tce_settings.json
├── .env.qa / .env.ultra / .env.localhost
├── conftest.py                 # Session/test fixtures & failure screenshot hook
├── pytest.ini                  # Pytest configuration & custom markers
├── requirements.txt            # Python dependencies
└── run_suite.py                # CLI runner with environment sync & HTML reporting
```

### Configuration & Maintenance Reference

| Task | Target File |
|---|---|
| Update PINs, credentials, or URLs | `.env.qa` / `.env.ultra` / `.env.localhost` |
| Maintain shared locators & UI actions | `pages/client_helper.py` |
| Adjust Class/Topic test data mapping | `config/class_map.py` |
| Add or update automated test cases | `tests/test_<module>.py` |
| Reference manual test specifications | `docs/REVISION-4-TEST-CASES-REVIEW.xlsx` |

---

## Writing Tests

### Guest Mode (`guest_page` fixture)

Launches the client into Guest Mode without signing in:

```python
from playwright.sync_api import expect
from pages.client_helper import expect_guest_mode, draw_stroke, board_paths

def test_guest_pen_stroke(guest_page):
    expect_guest_mode(guest_page)
    before = board_paths(guest_page).count()
    draw_stroke(guest_page)
    expect(board_paths(guest_page)).to_have_count(before + 1)
```

### Authenticated Teacher (`teacher` fixture)

Signs in using the configured PIN, waits for the board to settle, and opens the requested `class_map` location:

```python
import pytest
from pages.client_helper import draw_stroke, wait_for_board_save

@pytest.mark.class_map("scratchBoard")
def test_teacher_board_save(teacher):
    draw_stroke(teacher, (340, 290), (520, 350))
    wait_for_board_save(teacher)
```

### Known Defects (`xfail`)

```python
import pytest

@pytest.mark.xfail(reason="Known Defect: describe the confirmed application issue.")
def test_known_defect(teacher):
    ...
```

---

## Reports & Diagnostics

- **HTML Reports:** Generated after each run at `reports/<timestamp>_<env>/report.html` (with one-click `OPEN-REPORT.cmd`).
- **Failure Evidence:** On any unexpected failure, `reports/<timestamp>_<env>/evidence/index.html` packages the failure screenshot, Playwright `trace.zip`, console/page errors, failed HTTP requests, and traceback (with `OPEN-EVIDENCE.cmd`).
- **Markdown & Build Comparison:** `reports/LATEST-<ENV>-RUN-REPORT.md` includes module-wise results and build-to-build comparison against the previous run on the same server.
- **All-Runs History Dashboard:** `reports/index.html` tracks all historical runs; start `python run_suite.py serve` to browse and delete old reports.

---

## Troubleshooting

| Issue | Resolution |
|---|---|
| `Teach window did not open within 35s` | Terminate any stuck process (`taskkill /F /IM "Tata ClassEdge School.exe"`) and verify the target server is reachable. |
| `Client profile URL does not match BASE_URL` | Re-sync settings using `python utils/env_switcher.py <qa\|ultra\|localhost>`. |
| `ModuleNotFoundError` when running `pytest` | Ensure `.venv` is activated (`.\.venv\Scripts\Activate.ps1`) or invoke `.\.venv\Scripts\python.exe -m pytest`. |
