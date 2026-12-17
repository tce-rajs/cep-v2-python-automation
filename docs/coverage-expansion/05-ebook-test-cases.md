# Gap Category E: E-Book Test Cases (Gap 15)

---

### `EXP-EBK-01`: E-Book Zoom – Zoom In, Zoom Out, and Reset Restores Viewport Scale
- **Test Case ID:** `EXP-EBK-01`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_smk_ebk_05_ebook_zoom_in_out_and_reset`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("ebook") | (teacher, cleanup) | _open_ebook, open_tool_panel, click_visual, close_players`
- **Test Case Title:** E-Book Zoom – Zoom In, Zoom Out, and Reset Restores Viewport Scale
- **Related Coverage Gap:** Gap 15 – E-Book Zoom & Search *(note: existing `test_smk_ebk_04_ebook_zoom_and_close` in `test_10` actually tests Linked Resource page preservation, not zoom)*
- **Priority:** High
- **Preconditions:** Teacher signed in on `ebook` class map (`Class 11 A Mathematics`); E-Book opened via `_open_ebook(teacher, cleanup)`.
- **Test Data:** Active E-Book page 1 (`pdfViewer` / ebook page canvas).
- **Step-by-Step Actions:**
  1. Open E-Book (`_open_ebook`) and wait for page 1 canvas/viewport to render; record `start_w = page_el.bounding_box()["width"]`.
  2. Open E-Book zoom controls (or `open_tool_panel(teacher, "gtZoom")` -> `[data-qa-id="toolbar-zoom-in-btn"]`) and click Zoom In.
  3. Record `zoomed_w = page_el.bounding_box()["width"]`.
  4. Click Zoom Out (`toolbar-zoom-out-btn` or ebook zoom-out control) and record `out_w`.
  5. Click Reset (`toolbar-zoom-reset-btn` or ebook zoom-reset control) and record `reset_w`.
- **Expected Result:** Zoom In widens rendered E-Book page (`> 1.1x`), Zoom Out reduces width (`< 0.95x zoomed_w`), and Reset restores `start_w` within `±5%`.
- **Specific Assertions Required:**
  - `zoomed_w > start_w * 1.1`
  - `out_w < zoomed_w * 0.95`
  - `start_w * 0.95 < reset_w < start_w * 1.05`
- **Negative Scenarios:** Repeated Zoom Out at minimum zoom level does not shrink canvas to `0px` or crash viewer.
- **Cleanup & Post-Test State:** `close_players(teacher)` and verify `svg_board(teacher)` visible.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_10_ebook_and_players.py` (`_open_ebook`, `test_smk_ebk_04`), `tests/test_08_pdf_worksheet.py` (`test_smk_pdf_04`).
- **Dependencies / Blockers:** Verify whether E-Book uses `gtZoom` toolbar controls or dedicated `.ebook-player` zoom buttons in current build.

---

### `EXP-EBK-02`: E-Book Search – Text Search Highlights Match and Navigates to Target Page
- **Test Case ID:** `EXP-EBK-02`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_smk_ebk_06_ebook_text_search_and_jump`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("ebook") | (teacher, cleanup) | _open_ebook, close_players`
- **Test Case Title:** E-Book Search – Text Search Highlights Match and Navigates to Target Page
- **Related Coverage Gap:** Gap 15 – E-Book Zoom & Search
- **Priority:** High
- **Preconditions:** Teacher signed in on `ebook` class map; E-Book opened on page 1.
- **Test Data:** Search term present on a later page or TOC chapter title (e.g., extracted dynamically from chapter 2 title or known keyword in Class 11 Math E-Book).
- **Step-by-Step Actions:**
  1. Open E-Book search bar/panel inside the E-Book reader.
  2. Derive a known term from chapter 2/3 TOC text (or configured `ebook_search_term`) and enter it in the search input.
  3. Trigger search and verify match count / result list appears (`> 0` matches).
  4. Click the first result (or Next Match) and verify current page indicator / rendered text updates to the matching page.
  5. Clear search input and verify search highlights/results clear cleanly.
- **Expected Result:** Search locates matching occurrences in the E-Book, navigates to the matching page on selection, and clears cleanly.
- **Specific Assertions Required:**
  - `matches.count() > 0`
  - After selecting match: page number updates or highlighted match element is visible in viewport.
  - After clear: search results list is empty/hidden.
- **Negative Scenarios:** Searching while on page 1 and jumping to a match on page >1 must keep TOC drawer/controls responsive.
- **Cleanup & Post-Test State:** `close_players(teacher)`.
- **Automation Feasibility:** **Fully Automatable** *(confirm E-Book search control `data-qa-id` / input selector in current build)*.
- **Reference Files:** `tests/test_10_ebook_and_players.py` (`_open_ebook`, `test_smk_ebk_02`).
- **Dependencies / Blockers:** Verify E-Book reader exposes in-book text search in current QA/Ultra build.

---

### `EXP-EBK-03`: E-Book Search – Non-Matching Query Shows Empty State Without Breaking Navigation
- **Test Case ID:** `EXP-EBK-03`
- **Target Python File & Function:** `tests/test_10_ebook_and_players.py :: test_tm_ebk_04_ebook_search_no_match_empty_state`
- **Fixtures, Markers & Helpers:** `@pytest.mark.class_map("ebook") | (teacher, cleanup) | _open_ebook, TEST_DATA["no_match_search"], close_players`
- **Test Case Title:** E-Book Search – Non-Matching Query Shows Empty State Without Breaking Navigation
- **Related Coverage Gap:** Gap 15 – E-Book Zoom & Search
- **Priority:** Medium
- **Preconditions:** Teacher signed in on `ebook` class map; E-Book opened on page 1.
- **Test Data:** `TEST_DATA["no_match_search"]` (`"zzznomatch"`).
- **Step-by-Step Actions:**
  1. Open E-Book search input and enter `"zzznomatch"`.
  2. Trigger search and verify 0 matches / `"No results found"` (or `"0 results"`) indicator is displayed.
  3. Clear search and click Next Page (`li.page-item.next-item button`).
  4. Verify E-Book navigates to page `2`.
- **Expected Result:** Non-matching search displays an explicit zero-match state and leaves page navigation fully functional.
- **Specific Assertions Required:**
  - `expect(no_match_indicator).to_be_visible()` and `matches.count() == 0`
  - `expect(teacher.locator("li.page-item.number-item.current")).to_have_text(re.compile(r"^\s*2\s*$"))`
- **Negative Scenarios:** Empty/whitespace search submission does not crash viewer or jump away from page 1.
- **Cleanup & Post-Test State:** `close_players(teacher)`.
- **Automation Feasibility:** **Fully Automatable**.
- **Reference Files:** `tests/test_10_ebook_and_players.py`, `config/test_data.py` (`no_match_search`).
- **Dependencies / Blockers:** Same as `EXP-EBK-02`.
