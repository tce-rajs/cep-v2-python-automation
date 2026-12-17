# Gap Category B: Playlist and Resource Test Cases (Gaps 6–9)

---

### `EXP-PL-01`: Playlist Reorder – Drag-and-Drop Card Reordering & Persistence
- **Test Case ID:** `EXP-PL-01`
- **Target Python File & Function:** `tests/test_06_teach_playlist.py :: test_smk_pl_08_playlist_edit_reorder_persists`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | ensure_playlist_visible, settled_card_titles, open_playlist_options, select_topic_by_index`
- **Test Case Title:** Playlist Reorder – Drag-and-Drop Card Reordering & Persistence
- **Related Coverage Gap:** Gap 6 – Playlist Reorder
- **Priority:** High
- **Preconditions:** Teacher signed in on `scratchBoard` (editable topic with `>= 3` playlist cards).
- **Test Data:** Existing cards on `scratchBoard` (or 2 temporary PNG cards if needed to ensure `>= 3` cards).
- **Step-by-Step Actions:**
  1. Open Playlist (`ensure_playlist_visible`) and record `orig_titles = settled_card_titles(teacher)`.
  2. Open Options -> Edit mode (`[data-qa-id="playlist-filter-menu-edit-btn"]`).
  3. Drag the first card's reorder handle (or card) past the second card (`drag_to` / `mouse.move/down/move/up`), then click `Finish Editing`.
  4. Verify `after_titles != orig_titles` and `after_titles[0] == orig_titles[1]`.
  5. Switch to `scratch_topic_b` and back to `scratch_topic_a` (and/or reload), then re-check `settled_card_titles(teacher)`.
- **Expected Result:** Card order updates immediately, persists across topic switch, and contains the exact same set of cards.
- **Specific Assertions Required:**
  - `sorted(after_titles) == sorted(orig_titles)` and `after_titles != orig_titles`
  - After topic round-trip: `settled_card_titles(teacher) == after_titles`.
- **Negative Scenarios:** Dragging a card onto itself or outside the playlist strip leaves `orig_titles` unchanged.
- **Cleanup & Post-Test State:** Restore original card order via Edit mode (or Reset Playlist if confirmed) and remove any temp cards.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(live Ultra `v 1.0.1` inspection showed `.resource-playlist--item` has `draggable=null` and 0 explicit drag-handle elements in Edit mode; requires verifying whether pointer/CDK drag reorder is enabled on the target build)*.
- **Reference Files:** `tests/test_06_teach_playlist.py`, `pages/client_helper.py` (`settled_card_titles`, `open_playlist_options`).
- **Dependencies / Blockers:** Confirm pointer/CDK drag reordering support on `.resource-playlist--item` in current build.

---

### `EXP-PL-02`: Playlist Reorder – Boundary & Read-Only Topic Guard
- **Test Case ID:** `EXP-PL-02`
- **Target Python File & Function:** `tests/test_06_teach_playlist.py :: test_smk_pl_09_playlist_reorder_blocked_outside_edit`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("playlistGeneral") | (teacher, cleanup) | ensure_playlist_visible, settled_card_titles, open_playlist_options, close_playlist_options`
- **Test Case Title:** Playlist Reorder – Boundary & Read-Only Topic Guard
- **Related Coverage Gap:** Gap 6 – Playlist Reorder
- **Priority:** Medium
- **Preconditions:** Teacher signed in on a topic with `<= 1` card or non-editable curriculum topic.
- **Test Data:** Curriculum topic (`playlistGeneral`) vs 1-card topic.
- **Step-by-Step Actions:**
  1. Open Playlist Options (`open_playlist_options`).
  2. Attempt to drag card without entering Edit mode.
  3. Verify card order does not change when Edit mode is inactive.
- **Expected Result:** Dragging cards outside Edit mode does not alter playlist order.
- **Specific Assertions Required:**
  - `settled_card_titles(teacher) == orig_titles` after drag attempt outside Edit mode.
- **Negative Scenarios:** Core curriculum cards cannot be permanently reordered without Edit mode.
- **Cleanup & Post-Test State:** Close Playlist Options (`close_playlist_options`).
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_06_teach_playlist.py`.
- **Dependencies / Blockers:** None.

---

### `EXP-PL-03`: Audio-only Resources – Playback, Pause/Resume, Seek, and Mute/Unmute
- **Test Case ID:** `EXP-PL-03`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_smk_oth_05_standalone_audio_play_pause_seek_mute`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("editableScience102") | (teacher, cleanup) | ensure_playlist_visible, close_players, cleanup_owned_asset`
- **Test Case Title:** Audio-only Resources – Playback, Pause/Resume, Seek, and Mute/Unmute
- **Related Coverage Gap:** Gap 7 – Audio-only Resources
- **Priority:** Medium
- **Preconditions:** Teacher signed in on topic containing a valid `.mp3` / audio card (or upload `sample-audio.mp3` via Add -> Create).
- **Test Data:** Audio asset `fixtures/assets/sample-audio.mp3` (requires adding a small valid `.mp3` asset or using a curriculum audio card).
- **Step-by-Step Actions:**
  1. Open the audio card from playlist (`dblclick`).
  2. Locate `<audio>` element / audio player controls and assert `readyState >= 2` and `duration > 0`.
  3. Click Play, wait 1.5s, and verify `currentTime` advances (`> 0.5s`).
  4. Click Pause, wait 1.5s, and verify `paused == True` and `currentTime` delta `< 0.05s`.
  5. Seek to 50% on progress bar, verify `abs(currentTime / duration - 0.5) < 0.15`.
  6. Toggle Mute -> assert `muted == True`; toggle Unmute -> assert `muted == False and volume > 0`.
- **Expected Result:** Standalone audio player plays, pauses, seeks, and mutes/unmutes accurately.
- **Specific Assertions Required:**
  - `readyState >= 2`, `duration > 0`, play delta `> 0.5`, pause delta `< 0.05`, seek ratio within `0.15`, mute/unmute state transitions.
- **Negative Scenarios:** Corrupt/0-byte audio file or unsupported format shows error/fallback rather than infinite spinner.
- **Cleanup & Post-Test State:** Close player (`close_players`) and remove uploaded audio card (`cleanup_owned_asset`).
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(requires `.mp3` test asset or curriculum audio card)*.
- **Reference Files:** `tests/test_07_video_player.py`, `tests/test_10_ebook_and_players.py` (`test_smk_oth_04` currently tests `.txt`).
- **Dependencies / Blockers:** `fixtures/assets/` currently has `sample.png`, `sample-3page.pdf`, `sample-notes.txt` — no `.mp3` asset yet.

---

### `EXP-PL-04`: Audio-only Resources – Closing Player or Switching Topic Stops Audio
- **Test Case ID:** `EXP-PL-04`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_smk_oth_06_closing_or_topic_switch_stops_audio`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("editableScience102") | (teacher, cleanup) | ensure_playlist_visible, close_players, select_topic_by_index, cleanup_owned_asset`
- **Test Case Title:** Audio-only Resources – Closing Player or Switching Topic Stops Audio
- **Related Coverage Gap:** Gap 7 – Audio-only Resources
- **Priority:** Medium
- **Preconditions:** Same as `EXP-PL-03`.
- **Test Data:** Same audio resource as `EXP-PL-03`.
- **Step-by-Step Actions:**
  1. Open audio resource and start playback (`paused == False`).
  2. Close player via `close_players(teacher)` and verify no active `<audio>` is playing across `page.frames`.
  3. Reopen audio resource, start playback, and switch to another topic (`select_topic_by_index`).
  4. Verify audio player closes and no `<audio>` remains playing.
- **Expected Result:** Closing player or switching topics immediately stops audio playback.
- **Specific Assertions Required:**
  - `all(el.paused for el in all_audio_elements)` after close and after topic switch.
- **Negative Scenarios:** Audio must not continue playing in background after dialog dismissal.
- **Cleanup & Post-Test State:** Close any open player and remove temp audio card.
- **Automation Feasibility:** **Automatable with Controlled Conditions** *(depends on `EXP-PL-03` audio asset)*.
- **Reference Files:** `tests/test_07_video_player.py` (`test_st_vid_05`, `test_tm_neg_02`).
- **Dependencies / Blockers:** Same as `EXP-PL-03`.

---

### `EXP-PL-05`: Annotation on Players – Draw & Erase on Image Player Without Polluting Board
- **Test Case ID:** `EXP-PL-05`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_smk_img_03_image_player_annotation_isolated_from_board`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("playlistGeneral") | (teacher, cleanup) | ensure_playlist_visible, activate_tool, board_paths, close_players`
- **Test Case Title:** Annotation on Players – Draw & Erase on Image Player Without Polluting Board
- **Related Coverage Gap:** Gap 8 – Annotation on Players
- **Priority:** High
- **Preconditions:** Teacher signed in on `playlistGeneral` (topic with `ic.Image` card) and clean `svg_board`.
- **Test Data:** `ic.Image` card; pen stroke `(450, 320)-(650, 380)`.
- **Step-by-Step Actions:**
  1. Record `board_before = board_paths(teacher).count()`.
  2. Open `ic.Image` card and verify `.player.image-player img` is visible.
  3. Activate `gtPen` (if toolbar annotation is available over Image Player), draw a stroke over the image, and verify annotation layer pixel/SVG change.
  4. Erase the annotation using `gtErase` and verify annotation clears.
  5. Close player (`close_players`) and inspect underlying `svg_board`.
- **Expected Result:** Annotations drawn on the open Image Player do not leak onto the main whiteboard `svg_board`.
- **Specific Assertions Required:**
  - Annotation renders on player overlay and clears on erase.
  - After `close_players`: `expect(board_paths(teacher)).to_have_count(board_before)`.
- **Negative Scenarios:** Verify closing Image Player without saving annotations discards transient overlay ink.
- **Cleanup & Post-Test State:** `close_players(teacher)`.
- **Automation Feasibility:** **Fully Automatable** *(verify whether Image Player exposes annotation toolbar in current build)*.
- **Reference Files:** `tests/test_10_ebook_and_players.py` (`test_st_img_01`), `tests/test_08_pdf_worksheet.py` (`test_st_pdf_04`).
- **Dependencies / Blockers:** Confirm Image Player annotation overlay support in current Teach Mode build.

---

### `EXP-PL-06`: Annotation on Players – Uploaded PDF Pen Annotation & Erase Round-Trip
- **Test Case ID:** `EXP-PL-06`
- **Target Python File & Function:** `tests/test_08_pdf_worksheet.py :: test_smk_pdf_06_uploaded_pdf_pen_annotation_and_erase`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("editableScience102") | (teacher, cleanup) | ensure_playlist_visible, open_tool_panel, activate_tool, close_players, cleanup_owned_asset`
- **Test Case Title:** Annotation on Players – Uploaded PDF Pen Annotation & Erase Round-Trip
- **Related Coverage Gap:** Gap 8 – Annotation on Players
- **Priority:** High
- **Preconditions:** Teacher signed in on `editableScience102` (or `scratchBoard`).
- **Test Data:** `fixtures/assets/sample-3page.pdf`, unique title `f"PdfErase-{int(time.time())}"`.
- **Step-by-Step Actions:**
  1. Upload `sample-3page.pdf` via Add -> Create and open it.
  2. Wait for page 1 render (`_ink_ratio > 0.0005`), record `base_ink`.
  3. Select coloured pen (`gtPen`), draw stroke across `(620, 480)-(900, 540)`, assert `drawn_ink > base_ink`.
  4. Activate `gtErase`, drag eraser across `(620, 480)-(900, 540)`, and assert ink decreases (`erased_ink < drawn_ink`).
  5. Close PDF and verify `svg_board` has no leaked PDF strokes.
- **Expected Result:** PDF pen annotation draws visibly and eraser removes/reduces the PDF annotation without affecting `svg_board`.
- **Specific Assertions Required:**
  - `drawn_ink > base_ink`
  - `erased_ink < drawn_ink`
- **Negative Scenarios:** Switching PDF pages while drawing does not crash or freeze close button.
- **Cleanup & Post-Test State:** `close_players` + `cleanup_owned_asset`.
- **Automation Feasibility:** **Fully Automatable** *(avoids `CR-06` blocker on curriculum worksheet by using uploaded PDF)*.
- **Reference Files:** `tests/test_08_pdf_worksheet.py` (`test_st_pdf_03`, `test_st_pdf_04`).
- **Dependencies / Blockers:** None.

---

### `EXP-PL-07`: Reset Playlist – Confirm Reset Restores Default Filters & Card Visibility
- **Test Case ID:** `EXP-PL-07`
- **Target Python File & Function:** `tests/test_06_teach_playlist.py :: test_smk_pl_10_confirm_reset_playlist_restores_cards`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("playlistGeneral") | (teacher, cleanup) | ensure_playlist_visible, settled_card_titles, open_playlist_options, close_playlist_options`
- **Test Case Title:** Reset Playlist – Confirm Reset Restores Default Filters & Card Visibility
- **Related Coverage Gap:** Gap 9 – Reset Playlist (Confirm workflow)
- **Priority:** High
- **Preconditions:** Teacher signed in on `playlistGeneral` (topic with multiple resource types).
- **Test Data:** Curriculum topic playlist with `>= 2` resource types.
- **Step-by-Step Actions:**
  1. Record `baseline = settled_card_titles(teacher)`.
  2. Open Playlist Options (`open_playlist_options`) and filter to a single resource type so visible cards `< len(baseline)`.
  3. Click `[data-qa-id="playlist-filter-menu-reset-btn"]`.
  4. Click **Confirm / Reset** in the confirmation prompt (instead of Cancel as in `test_smk_pl_06`).
  5. Verify all filters reset to checked and `settled_card_titles(teacher) == baseline`.
- **Expected Result:** Confirming Reset Playlist clears active filter restrictions and restores full default topic playlist.
- **Specific Assertions Required:**
  - Filtered count `< len(baseline)`
  - After confirm reset: `settled_card_titles(teacher) == baseline` and all filter checkboxes checked.
- **Negative Scenarios:** Confirming reset when playlist is already in default state is idempotent (`settled_card_titles == baseline`).
- **Cleanup & Post-Test State:** Close Playlist Options (`close_playlist_options`).
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_06_teach_playlist.py` (`test_smk_pl_02`, `test_smk_pl_06`).
- **Dependencies / Blockers:** None.

---

### `EXP-PL-08`: Reset Playlist – Confirm Reset Persists Across Topic Switch & Client Restart
- **Test Case ID:** `EXP-PL-08`
- **Target Python File & Function:** `tests/test_06_teach_playlist.py :: test_smk_pl_11_confirm_reset_playlist_persists_across_topics`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("scratchBoard") | (teacher, cleanup) | settled_card_titles, open_playlist_options, select_topic_by_index`
- **Test Case Title:** Reset Playlist – Confirm Reset Persists Across Topic Switch & Client Restart
- **Related Coverage Gap:** Gap 9 – Reset Playlist
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `scratchBoard`.
- **Test Data:** Temporary uploaded PNG card `f"ResetTmp-{int(time.time())}"` (if Reset removes/resets user customizations; otherwise filter/order state).
- **Step-by-Step Actions:**
  1. Record `baseline = settled_card_titles(teacher)` on `scratchBoard`.
  2. Modify playlist filter/order state, then confirm Reset Playlist.
  3. Switch to `scratch_topic_b` and back to `scratch_topic_a`.
  4. Verify `settled_card_titles(teacher) == baseline`.
- **Expected Result:** Reset state persists across topic navigation.
- **Specific Assertions Required:**
  - `settled_card_titles(teacher) == baseline` after topic round-trip.
- **Negative Scenarios:** Cancelling reset (`test_smk_pl_06`) must NOT revert modified state.
- **Cleanup & Post-Test State:** Clean up any temporary card if created.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_06_teach_playlist.py` (`test_smk_pl_06`).
- **Dependencies / Blockers:** Confirm whether Reset Playlist in Teach Mode resets only filter/order or also teacher-added resources.
