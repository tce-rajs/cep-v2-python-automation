# CEP v2 Automation Reference Guide

Merged reference covering application scope, session behavior, continuous-activity tests, and teardown rules for future maintenance.

---

## 1. Application Scope & Flow

- **In Scope:** Core **Teach Mode** (Header, Guest/Teacher Whiteboard, Curriculum, Playlist, Video/PDF/Quiz/eBook/Code Players, Add Resource, User Menu, Action Island) + **Plan Mode** (Content Library, Question Bank, Code Editor, Session).
- **Out of Scope:** Compass (`Explore It` / `Analyse It`), Magnet, Attendance, Checkpoint, and Second-Teacher workflows.
- **Client Flow:**
  1. Client launches in **Guest Mode** by default.
  2. Teacher signs in via **5-digit PIN** or **Password** (`School`, `User ID`, `Password`) to enter **Teach Mode**.
  3. Switching **Teaching <-> Planning** in the User Menu opens **Plan Mode** while keeping the active session.

---

## 2. Session & Continuous-Activity Reference

### Observed Session Parameters
- `sessionTimeout`: `300s` (5 minutes), `clientTimeout`: `2400s` (40 minutes), access token `expires_in: 299s`.
- Background token refresh (`POST /sso/extend` + `POST /sso/token`) occurs approximately every **4 minutes**.
- **Live Observation Note:** On QA builds tested on `2026-12-04`, refresh #3 was skipped at **12m 57s** and triggered `DELETE /sso/revoke` back to Guest Mode without an inactivity popup.

### Continuous-Activity Test Cases (`tests/test_16_session_continuous.py`)
| Test ID | Duration | Purpose |
|---|---|---|
| `TM-AUTH-08` | **5 Minutes** | Verify continuous 15s UI activity keeps the teacher signed in across 5 minutes. |
| `TM-AUTH-07` | **10 Minutes** | Verify continuous 15s UI activity keeps the teacher signed in across 10 minutes. |
| `TM-AUTH-09` | **15 Minutes** | Verify continuous 15s UI activity keeps the teacher signed in across 5m, 10m, and 15m checkpoints (past the 12m 57s boundary). |

---

## 3. Deferred Cleanup & Teardown Reference

| Area | Artifacts Created During Tests | Cleanup Action |
|---|---|---|
| **Guest Whiteboard** | Strokes, shapes, symbols, text boxes | Restart client or use **Clear Whiteboard** (ephemeral per launch). |
| **Teach Scratch Board** | Strokes, text boxes, backgrounds | Delete created objects, reset background to `No Background`, reset pen/eraser defaults, wait for save. |
| **Playlist & Resources** | Uploaded files, Library/Gallery additions, exported PDFs | Open Playlist `... -> Edit`, delete temporary cards (`×`), click `Finish Editing`. |
| **Plan Mode** | Temporary topics or uploaded resources | Delete temporary items in Plan Mode Content Library and click `Save`. |
| **UI State** | Toolbar side, Dark Mode, Playlist pin/filters | Restore starting toolbar side, unpin Playlist, and re-enable all Playlist filter types. |

---

## 4. Test-Case Workbooks

- **[REVISION-4-TEST-CASES-REVIEW.xlsx](./REVISION-4-TEST-CASES-REVIEW.xlsx)** — Single-tab (`Test Cases`, `169` cases) team review workbook.
- **[REVISION-4-MASTER-TEST-CASES.xlsx](./REVISION-4-MASTER-TEST-CASES.xlsx)** — Multi-sheet master workbook (`Summary`, `Feature List`, `Test Cases`, `Metadata & Traceability`, `Blocked Cases`, `New Scenarios`, `Retired Cases`).
