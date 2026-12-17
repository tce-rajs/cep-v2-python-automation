# Gap Category C: Device and Session Test Cases (Gaps 10–11)

---

### `EXP-DEV-01`: Touch Interactions – Single-Finger Touch Draw & Playlist Scroll Simulation
- **Test Case ID:** `EXP-DEV-01`
- **Target Python File & Function:** `tests/test_17_device_and_concurrency.py :: test_dev_01_single_finger_touch_draw_and_scroll`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | board_paths, ensure_playlist_visible, delete_path`
- **Test Case Title:** Touch Interactions – Single-Finger Touch Draw & Playlist Scroll Simulation
- **Related Coverage Gap:** Gap 10 – Touch / IFP Interactions
- **Priority:** Medium
- **Preconditions:** Electron / Chromium context launched with touch emulation enabled (`has_touch=True` or CDP `Touch.setTouchEmulationEnabled`), teacher signed in on `scratchBoard`.
- **Test Data:** Touch coordinates `(340, 300) -> (520, 360)` on SVG board; playlist horizontal swipe.
- **Step-by-Step Actions:**
  1. Record `before = board_paths(teacher).count()`.
  2. Dispatch single-touch `touchstart` -> `touchmove` -> `touchend` across `(340, 300)` to `(520, 360)` (via `page.touchscreen` / CDP `Input.dispatchTouchEvent`).
  3. Verify stroke is drawn (`board_paths == before + 1`).
  4. Dispatch horizontal touch swipe on playlist strip (`x: 600 -> 250`) and verify card `x` shifts left `> 20px`.
- **Expected Result:** Single-finger touch events draw a stroke and scroll the playlist strip cleanly.
- **Specific Assertions Required:**
  - `expect(board_paths(teacher)).to_have_count(before + 1)`
  - `before_card_box["x"] - after_card_box["x"] > 20`.
- **Negative Scenarios:** Single tap (`< 3px` movement) on canvas with `gtPen` does not scroll playlist or trigger accidental drag.
- **Cleanup & Post-Test State:** Delete drawn stroke via `delete_path`.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(requires touch-enabled browser/Electron CDP dispatch; does NOT validate physical IFP hardware)*.
- **Reference Files:** `tests/test_06_teach_playlist.py` (`test_smk_pl_04`), `D:\Projects\cep-v2-test-case-rebuild\tests\rev4\06-teach-playlist.spec.js` (CDP touch swipe).
- **Dependencies / Blockers:** Playwright `page.touchscreen` requires context `has_touch=True` or CDP `Input.dispatchTouchEvent`.

---

### `EXP-DEV-02`: IFP Multi-Touch – Two-Finger Pinch-to-Zoom and Two-Finger Pan
- **Test Case ID:** `EXP-DEV-02`
- **Target Python File & Function:** `tests/test_17_device_and_concurrency.py :: test_dev_02_ifp_multitouch_pinch_zoom_and_pan`
- **Fixtures, Markers & Helpers:** `@pytest.mark.skip(reason="MANUAL IFP: Requires physical multi-touch hardware") | (manual)`
- **Test Case Title:** IFP Multi-Touch – Two-Finger Pinch-to-Zoom and Two-Finger Pan
- **Related Coverage Gap:** Gap 10 – Touch / IFP Interactions
- **Priority:** Medium
- **Preconditions:** Physical IFP (Interactive Flat Panel) running Windows + `Tata ClassEdge School.exe`, teacher signed in on `scratchBoard` with 1 stroke drawn.
- **Test Data:** Two-finger pinch-out, pinch-in, and two-finger drag gestures on physical IFP screen.
- **Step-by-Step Actions:**
  1. Perform a two-finger pinch-out gesture on the whiteboard canvas.
  2. Observe zoom percentage readout and stroke visual scale.
  3. Perform a two-finger pinch-in gesture.
  4. Perform a two-finger simultaneous pan gesture across the canvas.
- **Expected Result:**
  - Pinch-out zooms in (`> 100%`), pinch-in zooms out, and two-finger pan translates viewport without drawing unintended pen strokes.
- **Specific Assertions Required:**
  - Zoom readout increases/decreases smoothly; `board_paths` count remains unchanged (no stray dots/lines created by multi-touch).
- **Negative Scenarios:** Rapid two-finger pinch must not freeze renderer or jump toolbar dock position.
- **Cleanup & Post-Test State:** Reset zoom to `100%` and delete test stroke.
- **Automation Feasibility:** **Manual IFP Validation Required** *(desktop mouse/single-touch emulation cannot validate hardware multi-touch gesture recognition)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_st_wb_06`).
- **Dependencies / Blockers:** Physical IFP touch display hardware.

---

### `EXP-DEV-03`: IFP Palm Rejection – Stylus Writing While Palm Rests on Screen
- **Test Case ID:** `EXP-DEV-03`
- **Target Python File & Function:** `tests/test_17_device_and_concurrency.py :: test_dev_03_ifp_palm_rejection_stylus_writing`
- **Fixtures, Markers & Helpers:** `@pytest.mark.skip(reason="MANUAL IFP: Requires physical IFP palm-rejection hardware") | (manual)`
- **Test Case Title:** IFP Palm Rejection – Stylus Writing While Palm Rests on Screen
- **Related Coverage Gap:** Gap 10 – Touch / IFP Interactions
- **Priority:** Medium
- **Preconditions:** Physical IFP with active stylus/touch support, teacher signed in on `scratchBoard` with `gtPen` active.
- **Test Data:** Simultaneous palm contact area + stylus stroke on IFP.
- **Step-by-Step Actions:**
  1. Record `before = board_paths(teacher).count()`.
  2. Rest palm on the whiteboard canvas while writing a word with the stylus.
  3. Lift stylus and palm.
- **Expected Result:** Only the stylus strokes are rendered; palm contact does not create blobs, stray paths, or accidental toolbar clicks.
- **Specific Assertions Required:**
  - `board_paths` contains only the intended stylus strokes; toolbar dock/active tool remains `gtPen`.
- **Negative Scenarios:** Resting palm alone for 3 seconds without stylus must create 0 paths.
- **Cleanup & Post-Test State:** Clear whiteboard test strokes.
- **Automation Feasibility:** **Manual IFP Validation Required** *(cannot be meaningfully validated via desktop Playwright mouse events)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py`.
- **Dependencies / Blockers:** Physical IFP hardware with palm-rejection driver.

---

### `EXP-DEV-04`: Concurrent Sessions – Same Teacher Active on Two Independent Clients (Board Sync)
- **Test Case ID:** `EXP-DEV-04`
- **Target Python File & Function:** `tests/test_17_device_and_concurrency.py :: test_dev_04_concurrent_sessions_board_sync`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, pw, cleanup) | launch_electron_client / browser context, draw_stroke, wait_for_board_save`
- **Test Case Title:** Concurrent Sessions – Same Teacher Active on Two Independent Clients (Board Sync)
- **Related Coverage Gap:** Gap 11 – Concurrent / Multi-Device Sessions
- **Priority:** High
- **Preconditions:** Same teacher (`VALID_PIN`) signed in simultaneously on Client A (Electron) and Client B (separate isolated browser/Electron host without `_kill_stray_clients` killing Client A) on `scratchBoard`.
- **Test Data:** Stroke A drawn on Client A; Stroke B drawn on Client B.
- **Step-by-Step Actions:**
  1. Sign in as `VALID_PIN` on both Client A and Client B on `scratchBoard`.
  2. Draw Stroke A on Client A and wait for `wait_for_board_save(client_a)`.
  3. Refresh/re-open `scratchBoard` on Client B and inspect `board_paths`.
  4. Verify whether single-session enforcement signs out Client A or both sessions coexist cleanly without corrupting saved board JSON.
- **Expected Result:** Application either enforces single-active-session cleanly or preserves valid board state without HTTP 500 or corrupted SVG.
- **Specific Assertions Required:**
  - Zero unhandled JS/renderer crashes; saved board remains valid JSON/SVG on server (`status < 500`).
- **Negative Scenarios:** Simultaneous save from both clients must not leave `board_paths` unreadable on reload.
- **Cleanup & Post-Test State:** Delete test strokes and close both clients cleanly.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(requires launching Client B as a Chromium web session or separate host, because local `utils/app_launcher.py` calls `taskkill /IM "Tata ClassEdge School.exe"`)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_st_wb_01`), `utils/app_launcher.py` (`L50-L56`).
- **Dependencies / Blockers:** `_kill_stray_clients()` in `utils/app_launcher.py` kills all local Electron processes; multi-client requires Chromium context + Electron or two machines.

---

### `EXP-DEV-05`: Concurrent Sessions – Playlist Mutation & SSO Token Isolation Across Two Clients
- **Test Case ID:** `EXP-DEV-05`
- **Target Python File & Function:** `tests/test_17_device_and_concurrency.py :: test_dev_05_concurrent_sessions_playlist_and_sso`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, pw, cleanup) | ensure_playlist_visible, cleanup_owned_asset, expect_guest_mode`
- **Test Case Title:** Concurrent Sessions – Playlist Mutation & SSO Token Isolation Across Two Clients
- **Related Coverage Gap:** Gap 11 – Concurrent / Multi-Device Sessions
- **Priority:** High
- **Preconditions:** Same teacher signed in on Client A (Electron) and Client B (isolated browser context) on `scratchBoard`.
- **Test Data:** Temporary PNG resource `f"ConcRes-{int(time.time())}"`.
- **Step-by-Step Actions:**
  1. Create `ConcRes-*` on Client A and confirm count == 1.
  2. On Client B, switch topics or refresh playlist and verify `ConcRes-*` appears (or if session was invalidated, Client B transitions cleanly to Guest Mode).
  3. Delete `ConcRes-*` on Client A and verify Client B reflects removal on refresh without phantom card errors.
- **Expected Result:** Playlist state and SSO session transitions remain consistent across concurrent sessions.
- **Specific Assertions Required:**
  - Either `ConcRes-*` syncs cleanly (`to_have_count(1)` then `0`), OR Client B cleanly redirects to Guest Mode (`expect_guest_mode`) with zero 5xx errors.
- **Negative Scenarios:** Double-clicking a card deleted on Client A from stale Client B shows graceful error rather than app crash.
- **Cleanup & Post-Test State:** Remove `ConcRes-*` and close Client B.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(same multi-client constraint as `EXP-DEV-04`)*.
- **Reference Files:** `tests/test_06_teach_playlist.py`, `tests/test_16_session_continuous.py`.
- **Dependencies / Blockers:** Same as `EXP-DEV-04`.
