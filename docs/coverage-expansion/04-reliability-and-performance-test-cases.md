# Gap Category D: Reliability and Performance Test Cases (Gaps 12–14)

---

### `EXP-REL-01`: Network Resilience – Mid-Save Disconnect, Reconnect, and Pending Save Recovery
- **Test Case ID:** `EXP-REL-01`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_rel_01_offline_draw_reconnect_pending_save`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | context.set_offline, draw_stroke, wait_for_board_save, delete_path`
- **Test Case Title:** Network Resilience – Mid-Save Disconnect, Reconnect, and Pending Save Recovery
- **Related Coverage Gap:** Gap 12 – Network Resilience
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`; Action Island or board save indicator visible.
- **Test Data:** Stroke 1 `(330, 290)-(490, 330)` drawn while offline; Stroke 2 `(330, 350)-(490, 390)` drawn after reconnect.
- **Step-by-Step Actions:**
  1. Set network offline via `teacher.context.set_offline(True)`.
  2. Draw Stroke 1 and verify offline/unsaved state (`Not saved` / `.wb-island--bad` or save error indicator).
  3. Restore network via `teacher.context.set_offline(False)`.
  4. Draw Stroke 2 (or trigger save) and wait for `wait_for_board_save(teacher)`.
  5. Reload/re-open `scratchBoard` and verify both Stroke 1 and Stroke 2 are present.
- **Expected Result:** Offline draw does not crash the app; after reconnect, pending/subsequent board state saves and persists on reload.
- **Specific Assertions Required:**
  - Offline: `expect(_path_by_data(teacher, d1)).to_have_count(1)` (stroke preserved locally in DOM) and unsaved indicator shown.
  - After reconnect + save + reload: both `d1` and `d2` have count `1`.
- **Negative Scenarios:** Prolonged offline state (15s) must not trigger silent sign-out while user is actively drawing.
- **Cleanup & Post-Test State:** Always restore `teacher.context.set_offline(False)` in `cleanup` and delete both strokes.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(uses Playwright `context.set_offline`; note `test_tm_neg_01` is currently BLOCKED pending offline-sync product spec)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_tm_neg_01`), `tests/test_15_action_island.py` (`test_island_03`).
- **Dependencies / Blockers:** Confirm expected offline auto-retry vs manual-edit-retry behavior in Teach Mode.

---

### `EXP-REL-02`: Network Resilience – Request Timeout During Resource Upload & Retry
- **Test Case ID:** `EXP-REL-02`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_rel_02_upload_timeout_and_retry_recovery`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("editableScience102") | (teacher, cleanup) | teacher.route, teacher.unroute, playlist_cards, cleanup_owned_asset`
- **Test Case Title:** Network Resilience – Request Timeout During Resource Upload & Retry
- **Related Coverage Gap:** Gap 12 – Network Resilience
- **Priority:** High
- **Preconditions:** Teacher signed in on `editableScience102`.
- **Test Data:** `fixtures/assets/sample.png`, title `f"NetTimeout-{int(time.time())}"`.
- **Step-by-Step Actions:**
  1. Register route interception on `**/tce-teach-api/**/serve/custom/asset**` that aborts/times out the first `POST` (`route.abort("timedout")`), then passes subsequent requests (`route.continue_()`).
  2. Open Add -> Create, upload `sample.png` with title `NetTimeout-*`, and click Submit.
  3. Verify upload failure feedback (`Not added` / error toast) and confirm card is NOT duplicated in playlist.
  4. Unroute / allow retry and re-submit `NetTimeout-*`.
- **Expected Result:** Timed-out upload surfaces an explicit failure state without freezing the modal/app; retry succeeds cleanly with count `== 1`.
- **Specific Assertions Required:**
  - On timeout: failure banner/toast visible and `playlist_cards(teacher).filter(has_text=title)` count `== 0`.
  - After retry: `expect(playlist_cards(teacher).filter(has_text=title)).to_have_count(1, timeout=20000)`.
- **Negative Scenarios:** Double-clicking Submit during a slow/timed-out request must not create duplicate cards.
- **Cleanup & Post-Test State:** `unroute(...)` and `cleanup_owned_asset(teacher, title)`.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(uses Playwright `page.route()` fault injection)*.
- **Reference Files:** `tests/test_15_action_island.py` (`test_island_07`), `tests/test_11_add_resource.py`.
- **Dependencies / Blockers:** None.

---

### `EXP-REL-03`: Whiteboard Save Failure Recovery – Auto-Save Server 500/503 Recovery
- **Test Case ID:** `EXP-REL-03`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_rel_03_autosave_server_503_recovery`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | teacher.route, teacher.unroute, draw_stroke, wait_for_board_save, delete_path`
- **Test Case Title:** Whiteboard Save Failure Recovery – Auto-Save Server 500/503 Recovery
- **Related Coverage Gap:** Gap 13 – Whiteboard Save Failure Recovery
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Stroke 1 `(340, 280)-(500, 320)`, Stroke 2 `(340, 350)-(500, 390)`.
- **Step-by-Step Actions:**
  1. Intercept whiteboard save endpoint (`**/api/*/serve/wb**` `POST`/`PUT`) to return HTTP `503` for the first save attempt only.
  2. Draw Stroke 1 and verify error/unsaved state is surfaced (not silent `Saved`).
  3. Allow subsequent save requests (`route.continue_()`) and draw Stroke 2 (or trigger save).
  4. Wait for `Saved` / `wait_for_board_save(teacher)`, then switch topics and return to `scratchBoard`.
- **Expected Result:** Server `503` does not falsely show `Saved` and does not lose Stroke 1 from the canvas; subsequent save persists both strokes.
- **Specific Assertions Required:**
  - During `503`: `expect(_island(teacher)).not_to_have_class(re.compile(r"\bwb-island--ok\b"))` (or error indicator visible).
  - After recovery + topic round-trip: both `d1` and `d2` have count `1`.
- **Negative Scenarios:** Repeated `500` responses must not trigger infinite rapid-fire retry loops (`<= 3` retries in 10s).
- **Cleanup & Post-Test State:** `unroute(...)` and delete both strokes.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(uses Playwright `page.route()` HTTP 503 injection)*.
- **Reference Files:** `tests/test_15_action_island.py` (`test_island_03`, `test_island_04b`).
- **Dependencies / Blockers:** Confirm exact whiteboard auto-save endpoint URL pattern in QA/Ultra.

---

### `EXP-REL-04`: Whiteboard Save Failure Recovery – Local Storage Quota / Storage Write Failure Guard
- **Test Case ID:** `EXP-REL-04`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_rel_04_local_storage_quota_failure_guard`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | draw_stroke, svg_board, delete_path`
- **Test Case Title:** Whiteboard Save Failure Recovery – Local Storage Quota / Storage Write Failure Guard
- **Related Coverage Gap:** Gap 13 – Whiteboard Save Failure Recovery
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Simulated `QuotaExceededError` on `Storage.prototype.setItem` via `page.evaluate`.
- **Step-by-Step Actions:**
  1. Wrap `Storage.prototype.setItem` in the test context to throw `DOMException('QuotaExceededError')` temporarily, while keeping `pageerror` listener active.
  2. Draw a stroke on `scratchBoard`, open/close playlist, and toggle theme/dock.
  3. Restore original `Storage.prototype.setItem` in `cleanup`.
- **Expected Result:** Local storage write failure is handled gracefully without crashing the Angular/Electron renderer or blocking whiteboard drawing.
- **Specific Assertions Required:**
  - Zero uncaught `pageerror` crashes; `expect(svg_board(teacher)).to_be_visible()` and `expect(_path_by_data(teacher, d)).to_have_count(1)`.
- **Negative Scenarios:** App must remain interactive (`gtErase` / `gtSelect` still functional) even when `localStorage` throws.
- **Cleanup & Post-Test State:** Restore `Storage.prototype.setItem` and delete drawn stroke.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(injects browser `Storage.prototype.setItem` override in test context)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py`, `conftest.py` (`pageerror` tracking).
- **Dependencies / Blockers:** None.

---

### `EXP-PRF-01`: Performance Edge Cases – Large Playlist (50+ Cards) Render & Scroll Responsiveness
- **Test Case ID:** `EXP-PRF-01`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_prf_01_large_playlist_50_cards_render_scroll`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("playlistGeneral") | (teacher, cleanup) | ensure_playlist_visible, settled_card_titles`
- **Test Case Title:** Performance Edge Cases – Large Playlist (50+ Cards) Render & Scroll Responsiveness
- **Related Coverage Gap:** Gap 14 – Performance Edge Cases
- **Priority:** Medium
- **Preconditions:** Teacher signed in on a topic with a 50+ card playlist (either seeded curriculum/test topic or API-mocked playlist payload of 50 cards).
- **Test Data:** 50+ playlist resource cards; baseline timing captured on a standard 5–10 card topic in the same run.
- **Step-by-Step Actions:**
  1. Measure baseline topic-switch-to-playlist-settled time (`T_base`) on `playlistGeneral`.
  2. Switch to the 50+ card topic and measure time until `settled_card_titles(teacher)` stabilizes (`T_large`).
  3. Scroll horizontally across the playlist strip (`mouse.wheel(600, 0)` x3) and filter by resource type.
  4. Verify zero renderer crashes, UI remains responsive, and `T_large` stays within a calibrated multiple of `T_base` (e.g., `T_large <= max(10.0s, 3 * T_base)` — **calibrated against the environment baseline rather than an arbitrary fixed number**).
- **Expected Result:** Large playlist renders all cards without freezing UI, scrolling/filtering remain functional, and settle time scales reasonably relative to baseline.
- **Specific Assertions Required:**
  - `len(settled_card_titles(teacher)) >= 50`
  - Scroll shifts card `x` position `> 20px`; filter isolates single type; zero `pageerror`s.
- **Negative Scenarios:** Rapidly clicking filter checkboxes on 50+ cards must not leave stale card lists.
- **Cleanup & Post-Test State:** Restore all filters and unroute mocked playlist if API seeding was used.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(requires 50+ card topic or `page.route` payload seeding; calibration baseline must be measured on QA/Ultra first)*.
- **Reference Files:** `tests/test_06_teach_playlist.py`, `pages/client_helper.py` (`settled_card_titles`).
- **Dependencies / Blockers:** Establish `T_base` on QA and Ultra hardware before enforcing numeric latency bounds.

---

### `EXP-PRF-02`: Performance Edge Cases – 100+ Strokes Canvas & Rapid Topic Switching Stability
- **Test Case ID:** `EXP-PRF-02`
- **Target Python File & Function:** `tests/test_18_reliability_and_performance.py :: test_prf_02_hundred_strokes_and_rapid_topic_switch`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | draw_stroke, board_paths, select_topic_by_index, delete_path`
- **Test Case Title:** Performance Edge Cases – 100+ Strokes Canvas & Rapid Topic Switching Stability
- **Related Coverage Gap:** Gap 14 – Performance Edge Cases
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** 100 SVG strokes drawn sequentially in a 10x10 grid; 10 rapid topic switches between `scratch_topic_a` and `scratch_topic_b`.
- **Step-by-Step Actions:**
  1. Record `before = board_paths(teacher).count()`.
  2. Draw 100 short strokes on `scratchBoard` (`gtPen`), verifying the 1st and 100th stroke render latency ratio stays bounded (`T_100th <= max(2.0s, 4 * T_1st)` — calibrated per run).
  3. Click Undo (`gtUndo`) and verify `board_paths` decrements by 1 (`before + 99`).
  4. Clear all test strokes (`clear-whiteboard` or cleanup), then perform 10 rapid switches between `scratch_topic_a` and `scratch_topic_b`.
  5. Wait for board settle on final topic and verify zero stale-topic strokes bled over and zero `pageerror`s occurred.
- **Expected Result:** 100+ strokes render and undo without severe degradation or renderer crash; rapid topic switching leaves clean, isolated board state.
- **Specific Assertions Required:**
  - `expect(board_paths(teacher)).to_have_count(before + 100)`
  - After Undo: `expect(board_paths(teacher)).to_have_count(before + 99)`
  - After rapid switching: final topic matches expected `topic_button` text and has zero strokes from the other topic.
- **Negative Scenarios:** Rapid topic switching must not leave loading spinner stuck indefinitely.
- **Cleanup & Post-Test State:** Clear whiteboard test strokes and wait for save.
- **Automation Feasibility:** **Fully Automatable** *(with baseline-relative timing criteria)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_st_wb_03`, `test_st_wb_05`).
- **Dependencies / Blockers:** None.
