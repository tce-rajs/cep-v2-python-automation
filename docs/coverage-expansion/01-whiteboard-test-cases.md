# Gap Category A: Whiteboard Test Cases (Gaps 1–5)

---

### `EXP-WB-01`: Magnet Tool – Open Magnet Panel & Verify All Classroom Action Tiles in Teach Mode
- **Test Case ID:** `EXP-WB-01`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_25_magnet_panel_classroom_actions`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher) | open_tool_panel, click_visual`
- **Test Case Title:** Magnet Tool – Open Magnet Panel & Verify All Classroom Action Tiles in Teach Mode
- **Related Coverage Gap:** Gap 1 – Magnet Tool *(verified on live Ultra `v 1.0.1`: `gtMagnet` opens the Magnet / Classroom Actions panel, not whiteboard object snapping)*
- **Priority:** Medium
- **Preconditions:** Teacher signed in via PIN (`VALID_PIN`) on `scratchBoard` topic.
- **Test Data:** `[data-qa-id="toolbar-tool-gtMagnet"]` panel buttons.
- **Step-by-Step Actions:**
  1. Verify `[data-qa-id="toolbar-tool-gtMagnet"]` is visible in Teach Mode (unlike Guest Mode in `test_smk_wlb_20`).
  2. Click `toolbar-tool-gtMagnet` (`open_tool_panel(teacher, "gtMagnet")`).
  3. Verify all 4 Magnet action tiles render: `toolbar-magnet-gtAINotices` (Notice), `toolbar-magnet-gtScreenRecord` (Learning Shorts), `toolbar-magnet-gtAIWorksheet` (Homework), and `toolbar-magnet-gtAttendance` (Attendance).
  4. Close the Magnet panel via `Escape` or toolbar click.
- **Expected Result:**
  - Step 1: Magnet tool is visible in Teach Mode.
  - Step 3: All 4 Magnet action buttons are visible and enabled.
- **Specific Assertions Required:**
  - `expect(teacher.locator('[data-qa-id="toolbar-magnet-gtAINotices"]')).to_be_visible()`
  - `expect(teacher.locator('[data-qa-id="toolbar-magnet-gtScreenRecord"]')).to_be_visible()`
  - `expect(teacher.locator('[data-qa-id="toolbar-magnet-gtAIWorksheet"]')).to_be_visible()`
  - `expect(teacher.locator('[data-qa-id="toolbar-magnet-gtAttendance"]')).to_be_visible()`
- **Negative Scenarios:** Verify Magnet panel closes cleanly on `Escape` without altering `board_paths`.
- **Cleanup & Post-Test State:** Close any open Magnet panel/modal.
- **Automation Feasibility:** **Fully Automatable** *(verified on live Ultra `v 1.0.1`)*.
- **Reference Files:** `pages/client_helper.py` (`L212`), `tests/test_03_guest_whiteboard.py` (`test_smk_wlb_20`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-02`: Magnet Tool – Attendance / Homework / Learning Shorts Entry & Dismiss
- **Test Case ID:** `EXP-WB-02`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_26_magnet_attendance_entry_and_close`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | open_tool_panel, click_visual, svg_board`
- **Test Case Title:** Magnet Tool – Attendance / Homework / Learning Shorts Entry & Dismiss
- **Related Coverage Gap:** Gap 1 – Magnet Tool
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Magnet panel action `[data-qa-id="toolbar-magnet-gtAttendance"]` / `[data-qa-id="toolbar-magnet-gtAIWorksheet"]`.
- **Step-by-Step Actions:**
  1. Open `gtMagnet` panel (`open_tool_panel(teacher, "gtMagnet")`).
  2. Click `[data-qa-id="toolbar-magnet-gtAttendance"]` (Attendance).
  3. Verify Attendance dialog/drawer opens cleanly with class context and close/dismiss it.
  4. Verify returning to `svg_board(teacher)` leaves toolbar and board intact.
- **Expected Result:** Clicking Magnet action opens its corresponding classroom workflow view and closes cleanly back to the whiteboard.
- **Specific Assertions Required:**
  - Attendance container visible after click; `expect(svg_board(teacher)).to_be_visible()` after close.
- **Negative Scenarios:** Closing Attendance without submitting preserves `"Pending"` status.
- **Cleanup & Post-Test State:** Close any open Magnet dialog.
- **Automation Feasibility:** **Fully Automatable** *(verified on live Ultra `v 1.0.1`)*.
- **Reference Files:** `pages/client_helper.py` (`L212`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-03`: Area Select – Marquee Multi-Object Selection, Group Move, and Group Delete
- **Test Case ID:** `EXP-WB-03`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_27_area_select_group_move_and_delete`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | draw_stroke, add_text_box, activate_tool("gtSelect"), delete_path, delete_text`
- **Test Case Title:** Area Select – Marquee Multi-Object Selection, Group Move, and Group Delete
- **Related Coverage Gap:** Gap 2 – Notice Tool / Area Select
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard` with empty canvas.
- **Test Data:** Stroke 1 `(260, 240)-(360, 280)`, Stroke 2 `(260, 320)-(360, 360)`, Text Box `"GroupItem"` at `(280, 390)`.
- **Step-by-Step Actions:**
  1. Draw both strokes and create the text box.
  2. Activate `gtSelect` and drag a marquee selection box from `(230, 210)` to `(430, 440)` enclosing all 3 objects.
  3. Drag the group selection `+120px` right.
  4. Press `Delete` (or click selection menu delete) on the active group selection.
- **Expected Result:**
  - Step 2: Selection bounding box encompasses all 3 objects.
  - Step 3: Both strokes and text box shift right by ~120px together.
  - Step 4: All 3 objects are deleted together.
- **Specific Assertions Required:**
  - `abs(s1_after["x"] - s1_before["x"]) > 90` and `abs(s2_after["x"] - s2_before["x"]) > 90` and `abs(tb_after["x"] - tb_before["x"]) > 90`.
  - After delete: `_path_by_data` for `s1`/`s2` count `0` and `board_texts` filter `"GroupItem"` count `0`.
- **Negative Scenarios:** Marquee drag in empty canvas region selects 0 objects and leaves existing objects unmoved.
- **Cleanup & Post-Test State:** Delete any remaining test objects if assertion fails midway.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_smk_wb_07`), `pages/client_helper.py` (`select_path`, `select_text`).
- **Dependencies / Blockers:** Confirm `gtSelect` supports marquee drag in Teach SVG canvas.

---

### `EXP-WB-04`: Notice Tool – Create, Display, and Dismiss Whiteboard Notice
- **Test Case ID:** `EXP-WB-04`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_28_magnet_notice_create_and_dismiss`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | open_tool_panel("gtMagnet"), click_visual`
- **Test Case Title:** Notice Tool – Create, Display, and Dismiss Whiteboard Notice
- **Related Coverage Gap:** Gap 2 – Notice Tool / Area Select
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard` on a build with Notice feature enabled.
- **Test Data:** Notice text `"Quiz in 5 mins"`.
- **Step-by-Step Actions:**
  1. Open `gtMagnet` panel and click `[data-qa-id="toolbar-magnet-gtAINotices"]` ("Notice — Send an update to students and parents").
  2. Enter `"Quiz in 5 mins"` in the notice form and submit/verify preview.
  3. Verify notice confirmation/status renders visibly.
  4. Dismiss/close the notice dialog.
- **Expected Result:** Notice dialog opens from `toolbar-magnet-gtAINotices`, validates input, and closes cleanly without removing board strokes.
- **Specific Assertions Required:**
  - `expect(teacher.locator('[data-qa-id="toolbar-magnet-gtAINotices"]')).to_be_visible()`
  - Notice dialog/form accepts `"Quiz in 5 mins"` and closes cleanly.
- **Negative Scenarios:** Empty notice submission is blocked or shows validation.
- **Cleanup & Post-Test State:** Close any open Notice dialog before teardown.
- **Automation Feasibility:** **Fully Automatable** *(selector `toolbar-magnet-gtAINotices` verified on live Ultra `v 1.0.1`)*.
- **Reference Files:** `tests/test_15_action_island.py` (`test_island_09`).
- **Dependencies / Blockers:** Confirm whether sending a Notice requires Magnet student roster enabled on the test org.

---

### `EXP-WB-05`: Object Resize – Corner Handle Resize & Aspect-Ratio Lock
- **Test Case ID:** `EXP-WB-05`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_29_object_resize_handles_and_aspect_lock`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | draw_shape, select_path, delete_path`
- **Test Case Title:** Object Resize – Corner Handle Resize & Aspect-Ratio Lock
- **Related Coverage Gap:** Gap 3 – Object Resize & Rotate
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** `gtDrawRect` `(320, 260)-(440, 340)` (120x80, ratio `1.5`).
- **Step-by-Step Actions:**
  1. Draw rectangle and select it with `gtSelect` (`select_path`).
  2. Verify 4 corner resize handles (`svg circle.selection-handle`) are attached and record `orig_box = rect.bounding_box()`.
  3. Drag the bottom-right `circle.selection-handle` by `(+80, +60)` and verify width & height increase.
  4. Hold `Shift` and drag `circle.selection-handle` by `(+60, +120)` to verify aspect-ratio behavior.
- **Expected Result:**
  - Step 2: 4 `circle.selection-handle` handles render on selection.
  - Step 3: Width increases by >60px and height increases by >40px.
  - Step 4: Locked resize preserves aspect ratio within `±0.05` (if Shift-lock is supported).
- **Specific Assertions Required:**
  - `expect(svg_board(teacher).locator("circle.selection-handle")).to_have_count(4)`
  - `resized["width"] > orig_box["width"] + 50` and `resized["height"] > orig_box["height"] + 30`
- **Negative Scenarios:** Dragging resize handle inward past minimum size does not invert or vanish the shape (`width > 5 and height > 5`).
- **Cleanup & Post-Test State:** Delete rectangle via `delete_path`.
- **Automation Feasibility:** **Fully Automatable** *(verified 4 `circle.selection-handle` elements on live Ultra `v 1.0.1`)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_smk_wb_07`), `pages/client_helper.py` (`select_path`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-06`: Object Rotate – Rotation Handle & Persisted Transform Across Restart
- **Test Case ID:** `EXP-WB-06`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_30_object_rotate_persists_across_restart`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (pw, request) | launch_electron_client, sign_in_with_pin, apply_class_map, draw_shape, select_path, wait_for_board_save, delete_path`
- **Test Case Title:** Object Rotate – Rotation Handle & Persisted Transform Across Restart
- **Related Coverage Gap:** Gap 3 – Object Resize & Rotate
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** `gtDrawRect` `(360, 260)-(480, 320)`.
- **Step-by-Step Actions:**
  1. Draw rectangle and select via `gtSelect`.
  2. Verify `circle.rotation-handle` is attached and record `before_transform = rect.get_attribute("transform") or ""`.
  3. Drag `svg_board(teacher).locator("circle.rotation-handle")` in an arc (`+70px` right, `+70px` down).
  4. Wait for board save (`wait_for_board_save`), restart client, and re-open `scratchBoard`.
- **Expected Result:** SVG `transform` updates with rotation angle and persists across client restart.
- **Specific Assertions Required:**
  - `expect(svg_board(teacher).locator("circle.rotation-handle")).to_have_count(1)`
  - `after_transform != before_transform` and `"rotate(" in after_transform` (or `matrix(`).
  - After restart: restored path `transform` matches `after_transform`.
- **Negative Scenarios:** Cancelling/deselecting without dragging handle leaves `transform` unchanged.
- **Cleanup & Post-Test State:** Delete rotated rectangle on restarted client and save.
- **Automation Feasibility:** **Fully Automatable** *(verified `circle.rotation-handle` on live Ultra `v 1.0.1`)*.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_st_wb_01`, `test_smk_wb_07`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-07`: Additional Shapes – Line, Arrow, Triangle, and Polygon Drawing in Teach Mode
- **Test Case ID:** `EXP-WB-07`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_31_additional_shapes_line_arrow_triangle_polygon`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | draw_shape, board_paths, wait_for_board_save, delete_path`
- **Test Case Title:** Additional Shapes – Line, Arrow, Triangle, and Polygon Drawing in Teach Mode
- **Related Coverage Gap:** Gap 4 – Additional Shapes
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Verified `gtShapes` controls: `toolbar-shape-gtDrawLine`, `toolbar-shape-gtlinerightarrow`, `toolbar-shape-gtEquilateraltriangle`, `toolbar-shape-gtPolygon` (plus `gtlineleftarrow`, `gtlinebotharrow`, `gtRighttriangle`, `gtIsoscelestriangle`, `gtParallelogram`, `gtRhombus`, `gtSemicircle`, `gtSquare`, `gtinsertoval`).
- **Step-by-Step Actions:**
  1. Open `gtShapes` panel and record initial `board_paths` count.
  2. Draw/insert `gtDrawLine`, `gtlinerightarrow`, `gtEquilateraltriangle`, and `gtPolygon` at distinct coordinates.
  3. Measure each created SVG element's bounding box and `d` / `points` geometry.
  4. Wait for board save and reload/reselect topic to confirm persistence.
- **Expected Result:** Each shape renders as a distinct non-degenerate SVG path/polygon and persists after save.
- **Specific Assertions Required:**
  - `expect(board_paths(teacher)).to_have_count(before + 4)` (or `+N` for multi-path arrows).
  - Each shape has `box["width"] > 30` (and `box["height"] > 30` for 2D shapes).
- **Negative Scenarios:** Clicking a shape tool and clicking once without dragging (<3px) does not leave stray micro-shapes.
- **Cleanup & Post-Test State:** Delete all created shapes and wait for save.
- **Automation Feasibility:** **Fully Automatable** *(all 19 `gtShapes` `data-qa-id`s verified on live Ultra `v 1.0.1`)*.
- **Reference Files:** `pages/client_helper.py` (`draw_shape`, `L566`), `tests/test_04_teach_whiteboard.py` (`test_smk_wb_06`, `test_smk_wb_10`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-08`: Additional Shapes – Teach Mode More Symbols Insertion & Persistence
- **Test Case ID:** `EXP-WB-08`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_32_teach_more_symbols_insert_and_persist`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | open_tool_panel("gtShapes"), click_visual, select_topic_by_index, wait_for_board_save`
- **Test Case Title:** Additional Shapes – Teach Mode More Symbols Insertion & Persistence
- **Related Coverage Gap:** Gap 4 – Additional Shapes (More Symbols)
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** `[data-qa-id="toolbar-shape-gtMoreShapes"]` symbol palette.
- **Step-by-Step Actions:**
  1. Record initial `svg_board(teacher).locator("*").count()`.
  2. Open `gtShapes` -> click `toolbar-shape-gtMoreShapes`.
  3. Select two distinct symbols (e.g., index 0 and index 2) and place them on the board.
  4. Wait for board save, switch to `scratch_topic_b`, and return to `scratch_topic_a`.
- **Expected Result:** Both symbols attach to SVG board, remain isolated from Topic B, and persist on Topic A.
- **Specific Assertions Required:**
  - `expect(svg_board(teacher).locator("*")).to_have_count(before + 2)` (or matching symbol group count).
  - Topic B does not contain the inserted symbols; returning to Topic A preserves them.
- **Negative Scenarios:** Closing `gtMoreShapes` panel without selecting a symbol adds 0 elements.
- **Cleanup & Post-Test State:** Delete inserted symbol elements via `gtSelect` + Delete and save.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_03_guest_whiteboard.py` (`test_smk_wlb_05`), `tests/test_04_teach_whiteboard.py` (`test_st_wb_03`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-09`: Complete Text Formatting – Italic, Underline, Font Size, and Alignment in Teach Mode
- **Test Case ID:** `EXP-WB-09`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_33_teach_text_italic_underline_size_align`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | add_text_box, select_text, click_visual, delete_text`
- **Test Case Title:** Complete Text Formatting – Italic, Underline, Font Size, and Alignment in Teach Mode
- **Related Coverage Gap:** Gap 5 – Complete Text Formatting
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Text `"Formatted Teach Note"`.
- **Step-by-Step Actions:**
  1. Create a text box via `add_text_box(teacher, "Formatted Teach Note", 450, 280)` and select it (`select_text`).
  2. Click Italic (`toolbar-text-menu-italic-btn`), Underline (`toolbar-text-menu-underline-btn`), adjust Font Size (`toolbar-text-menu-font-slider`), and click Center Alignment (`toolbar-text-menu-align-center-btn`).
  3. Inspect computed styles on `created.locator('[contenteditable]').first`.
- **Expected Result:** Each formatting control updates the corresponding CSS property on the text editor.
- **Specific Assertions Required:**
  - `fontStyle == "italic"`
  - `"underline" in textDecorationLine`
  - `parseFloat(fontSize) != initial_font_size`
  - `textAlign == "center"`
- **Negative Scenarios:** Toggling Italic/Underline a second time reverts `fontStyle` to `"normal"` and removes `"underline"`.
- **Cleanup & Post-Test State:** Delete text box via `delete_text`.
- **Automation Feasibility:** **Fully Automatable** *(all `toolbar-text-menu-*` selectors verified on live Ultra `v 1.0.1`)*.
- **Reference Files:** `tests/test_03_guest_whiteboard.py` (`test_smk_wlb_07`), `pages/client_helper.py` (`select_text`).
- **Dependencies / Blockers:** None.

---

### `EXP-WB-10`: Complete Text Formatting – Teach Text Styles Persist Across Restart
- **Test Case ID:** `EXP-WB-10`
- **Target Python File & Function:** `tests/test_04_teach_whiteboard.py :: test_smk_wb_34_teach_text_formatting_persists_on_restart`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (pw, request) | launch_electron_client, add_text_box, select_text, hex_to_rgb, wait_for_board_save, delete_text`
- **Test Case Title:** Complete Text Formatting – Teach Text Styles Persist Across Restart
- **Related Coverage Gap:** Gap 5 – Complete Text Formatting
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Unique timestamped text `f"FmtPersist-{int(time.time())}"` with Bold + Italic + Colour `#1273DE`.
- **Step-by-Step Actions:**
  1. Create text box, apply Bold, Italic, and text colour `#1273DE`.
  2. Commit selection and wait for board save (`wait_for_board_save`).
  3. Restart Electron client, sign in, open `scratchBoard`.
  4. Inspect restored `foreignObject.text-element` styles.
- **Expected Result:** Restored text box retains text content, `fontWeight >= 600`, `fontStyle == "italic"`, and `color == hex_to_rgb("#1273DE")`.
- **Specific Assertions Required:**
  - `expect(restored).to_have_count(1, timeout=30000)`
  - `weight >= 600`, `style == "italic"`, `color == hex_to_rgb("#1273DE")`.
- **Negative Scenarios:** Formatting applied and immediately undone before save does not persist after restart.
- **Cleanup & Post-Test State:** Delete restored text box on restarted client and wait for save.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_04_teach_whiteboard.py` (`test_st_wb_02`), `tests/test_03_guest_whiteboard.py` (`test_smk_wlb_07`).
- **Dependencies / Blockers:** None.
