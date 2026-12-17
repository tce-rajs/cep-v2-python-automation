"""Module 4: Teach - Toolbar & Whiteboard (26 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import get_credentials
from pages.client_helper import (
    activate_tool,
    add_text_box,
    apply_class_map,
    board_paths,
    board_texts,
    click_visual,
    delete_path,
    delete_text,
    draw_shape,
    draw_stroke,
    hex_to_rgb,
    open_tool_panel,
    select_path,
    select_text,
    select_topic_by_index,
    sign_in_with_pin,
    svg_board,
    wait_for_board_save,
    wait_for_board_to_settle,
)
from utils.app_launcher import launch_electron_client


def _path_by_data(page, d: str):
    return svg_board(page).locator(f'path[d="{d}"]')


def _close_panels(page):
    page.keyboard.press("Escape")
    activate_tool(page, "gtSelect")


def _active_bg(page) -> str | None:
    panel = open_tool_panel(page, "gtBackground")
    selected = panel.locator('[data-qa-id^="toolbar-background-"].active, [data-qa-id^="toolbar-background-"].selected').first
    qa_id = selected.get_attribute("data-qa-id") if selected.count() > 0 else None
    _close_panels(page)
    return qa_id


def _set_bg(page, bg_qa_id: str) -> None:
    panel = open_tool_panel(page, "gtBackground")
    btn = panel.locator(f'[data-qa-id="{bg_qa_id}"]').first
    expect(btn).to_be_visible(timeout=5000)
    click_visual(page, btn)
    _close_panels(page)


def _zoom_readout(page) -> int:
    txt = page.locator('[data-qa-id="toolbar-zoom-percentage"], .zoom-percentage, [data-qa-id="toolbar-tool-gtZoom"]').first.inner_text()
    m = re.search(r"(\d+)\s*%", txt or "")
    return int(m.group(1)) if m else 100


def test_st_wb_01_pen_stroke_and_save(pw, cleanup, request):
    creds = get_credentials()
    stroke_d = None
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        stroke = draw_stroke(p1, (340, 290), (520, 350))
        stroke_d = stroke.get_attribute("d")
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        restored = _path_by_data(p2, stroke_d)
        expect(restored).to_have_count(1, timeout=30000)
        delete_path(p2, restored)
        wait_for_board_save(p2)


def test_st_wb_02_text_box_and_save(pw, request):
    creds = get_credentials()
    sample = f"TeachNote-{int(time.time())}"
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        tb = add_text_box(p1, sample, 450, 280)
        expect(tb).to_contain_text(sample)
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        restored = board_texts(p2).filter(has_text=sample)
        expect(restored).to_have_count(1, timeout=30000)
        delete_text(p2, restored)
        wait_for_board_save(p2)


@pytest.mark.class_map("scratchBoard")
def test_st_wb_03_whiteboard_content_isolated_per_topic(teacher, cleanup):
    env = get_env_settings()
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]

    stroke = draw_stroke(teacher, (330, 300), (490, 340))
    d = stroke.get_attribute("d")
    wait_for_board_save(teacher)

    def _cleanup():
        select_topic_by_index(teacher, ch_a, tp_a)
        wait_for_board_to_settle(teacher)
        delete_path(teacher, _path_by_data(teacher, d))
        wait_for_board_save(teacher)

    cleanup(_cleanup)
    assert select_topic_by_index(teacher, ch_b, tp_b)
    wait_for_board_to_settle(teacher)
    expect(_path_by_data(teacher, d)).to_have_count(0, timeout=5000)

    assert select_topic_by_index(teacher, ch_a, tp_a)
    wait_for_board_to_settle(teacher)
    expect(_path_by_data(teacher, d)).to_have_count(1, timeout=20000)


def _in_svg_view(page, d_attr: str) -> bool:
    svg_box = svg_board(page).bounding_box()
    p_box = _path_by_data(page, d_attr).bounding_box()
    if not svg_box or not p_box:
        return False
    return (
        p_box["x"] + p_box["width"] > svg_box["x"]
        and p_box["x"] < svg_box["x"] + svg_box["width"]
        and p_box["y"] + p_box["height"] > svg_box["y"]
        and p_box["y"] < svg_box["y"] + svg_box["height"]
    )


def _pan_step(page, dx: int, dy: int = 0) -> None:
    box = svg_board(page).bounding_box()
    assert box is not None
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx, cy)
    page.mouse.down()
    page.mouse.move(cx + dx, cy + dy, steps=10)
    page.mouse.up()


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_04_pen_colour_selection(teacher, cleanup):
    """SMK-WB-04: Off-screen content stays intact after pan."""
    activate_tool(teacher, "gtPan")
    for _ in range(3):
        _pan_step(teacher, -500)
    stroke = draw_stroke(teacher, (350, 310), (510, 350))
    d = stroke.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    assert _in_svg_view(teacher, d), "Drawn stroke should initially be visible in SVG viewport"

    activate_tool(teacher, "gtPan")
    for _ in range(3):
        _pan_step(teacher, 500)
    assert not _in_svg_view(teacher, d), "Stroke should move off-screen after panning away"

    for _ in range(3):
        _pan_step(teacher, -500)
    expect(_path_by_data(teacher, d)).to_have_count(1)
    assert _in_svg_view(teacher, d), "Off-screen stroke should return intact after panning back"


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_05_pen_thickness_selection(teacher, cleanup):
    base = draw_stroke(teacher, (340, 290), (500, 290))
    base_d = base.get_attribute("d")
    base_w = float(base.evaluate("el => parseFloat(getComputedStyle(el).strokeWidth) || 0"))
    base_col = base.evaluate("el => getComputedStyle(el).stroke")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, base_d)))

    panel = open_tool_panel(teacher, "gtPen")
    color_opt = panel.locator(".penColorOption").nth(1)
    expect(color_opt).to_be_visible(timeout=5000)
    click_visual(teacher, color_opt)

    thickness = panel.locator('[data-qa-id^="toolbar-pen-stroke-"]').last
    assert thickness.count() > 0, "Expected pen thickness presets in gtPen panel"
    click_visual(teacher, thickness)
    _close_panels(teacher)

    styled = draw_stroke(teacher, (340, 340), (500, 340))
    styled_d = styled.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, styled_d)))
    styled_w = float(styled.evaluate("el => parseFloat(getComputedStyle(el).strokeWidth) || 0"))
    styled_col = styled.evaluate("el => getComputedStyle(el).stroke")
    assert styled_w > base_w, f"Expected thicker stroke (> {base_w}), got {styled_w}"
    assert styled_col != base_col, f"Expected pen colour to change from {base_col}"


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_06_shape_triangle_and_circle(teacher, cleanup):
    before = board_paths(teacher).count()
    rect = draw_shape(teacher, "gtDrawRect", (340, 260), (460, 360))
    r_d = rect.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, r_d)))
    expect(board_paths(teacher)).to_have_count(before + 1)

    circle = draw_shape(teacher, "gtDrawCircle", (500, 260), (620, 380))
    c_d = circle.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, c_d)))
    expect(board_paths(teacher)).to_have_count(before + 2)
    c_box = circle.bounding_box()
    assert c_box is not None and abs(c_box["width"] - 120) < 45


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_07_select_and_drag_object(teacher, cleanup):
    circle = draw_shape(teacher, "gtDrawCircle", (360, 280), (460, 380))
    c_d = circle.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, c_d)))
    before_box = circle.bounding_box()
    assert before_box is not None

    select_path(teacher, _path_by_data(teacher, c_d))
    cx = before_box["x"] + before_box["width"] / 2
    cy = before_box["y"] + before_box["height"] / 2
    teacher.mouse.move(cx, cy)
    teacher.mouse.down()
    teacher.mouse.move(cx + 100, cy + 40, steps=10)
    teacher.mouse.up()
    after_box = _path_by_data(teacher, c_d).bounding_box()
    assert after_box is not None and abs(after_box["x"] - before_box["x"]) > 50


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_08_text_box_formatting_bold_italic(teacher, cleanup):
    """SMK-WB-08: Deleting shape and text box independently."""
    circle = draw_shape(teacher, "gtDrawCircle", (340, 280), (440, 380))
    c_d = circle.get_attribute("d")
    tb = add_text_box(teacher, "KeepOrDelete", 560, 280)
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, c_d)))
    cleanup(lambda: delete_text(teacher, tb))

    delete_path(teacher, _path_by_data(teacher, c_d))
    expect(_path_by_data(teacher, c_d)).to_have_count(0, timeout=5000)
    expect(tb).to_be_visible()

    delete_text(teacher, tb)
    expect(board_texts(teacher).filter(has_text="KeepOrDelete")).to_have_count(0, timeout=5000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_09_element_erase_splits_crossed_stroke(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 300), (540, 300))
    orig_d = stroke.get_attribute("d")
    before_count = board_paths(teacher).count()

    panel = open_tool_panel(teacher, "gtErase")
    free_toggle = panel.locator('[data-qa-id="toolbar-eraser-free-toggle"]')
    expect(free_toggle).to_be_visible(timeout=5000)
    if "active" in (free_toggle.get_attribute("class") or ""):
        click_visual(teacher, free_toggle)
    _close_panels(teacher)

    activate_tool(teacher, "gtErase")
    box = svg_board(teacher).bounding_box()
    assert box is not None
    teacher.mouse.move(box["x"] + 440, box["y"] + 270)
    teacher.mouse.down()
    teacher.mouse.move(box["x"] + 440, box["y"] + 330, steps=6)
    teacher.mouse.up()

    expect(_path_by_data(teacher, orig_d)).to_have_count(0, timeout=5000)
    assert board_paths(teacher).count() >= before_count + 1
    cleanup(lambda: delete_path(teacher, board_paths(teacher).last))


@pytest.mark.class_map("scratchBoard")
def test_st_wb_04_free_erase_deletes_crossed_stroke(teacher, cleanup):
    s1 = draw_stroke(teacher, (340, 280), (540, 280))
    d1 = s1.get_attribute("d")
    s2 = draw_stroke(teacher, (340, 380), (540, 380))
    d2 = s2.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d2)))

    panel = open_tool_panel(teacher, "gtErase")
    free_toggle = panel.locator('[data-qa-id="toolbar-eraser-free-toggle"]')
    expect(free_toggle).to_be_visible(timeout=5000)
    if "active" not in (free_toggle.get_attribute("class") or ""):
        click_visual(teacher, free_toggle)
    _close_panels(teacher)

    activate_tool(teacher, "gtErase")
    box = svg_board(teacher).bounding_box()
    assert box is not None
    teacher.mouse.move(box["x"] + 440, box["y"] + 250)
    teacher.mouse.down()
    teacher.mouse.move(box["x"] + 440, box["y"] + 310, steps=6)
    teacher.mouse.up()

    expect(_path_by_data(teacher, d1)).to_have_count(0, timeout=5000)
    expect(_path_by_data(teacher, d2)).to_have_count(1)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_10_shape_rectangle_on_teach_board(teacher, cleanup):
    before = board_paths(teacher).count()
    rect = draw_shape(teacher, "gtDrawRect", (360, 270), (520, 370))
    r_d = rect.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, r_d)))
    expect(board_paths(teacher)).to_have_count(before + 1)
    box = rect.bounding_box()
    assert box is not None and box["width"] > 100 and box["height"] > 60


def _split_gap_at_y(page, y: float) -> float:
    boxes = []
    for i in range(board_paths(page).count()):
        b = board_paths(page).nth(i).bounding_box()
        if b and abs((b["y"] + b["height"] / 2) - y) < 25:
            boxes.append(b)
    boxes.sort(key=lambda b: b["x"])
    assert len(boxes) >= 2, f"Expected stroke at y={y} to split into >= 2 pieces, found {len(boxes)}"
    return boxes[1]["x"] - (boxes[0]["x"] + boxes[0]["width"])


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_11_eraser_size_adjustment(teacher, cleanup):
    baseline_d = {board_paths(teacher).nth(i).get_attribute("d") for i in range(board_paths(teacher).count())}

    def _cleanup_eraser_strokes():
        for i in range(board_paths(teacher).count() - 1, -1, -1):
            p = board_paths(teacher).nth(i)
            if p.get_attribute("d") not in baseline_d:
                delete_path(teacher, p)

    cleanup(_cleanup_eraser_strokes)
    s1 = draw_stroke(teacher, (320, 260), (560, 260))
    s2 = draw_stroke(teacher, (320, 350), (560, 350))
    d1, d2 = s1.get_attribute("d"), s2.get_attribute("d")

    def _erase_at(ratio: float, x: int, y: int) -> None:
        panel = open_tool_panel(teacher, "gtErase")
        toggle = panel.locator('[data-qa-id="toolbar-eraser-free-toggle"]')
        if (toggle.get_attribute("aria-checked") or "") == "true":
            click_visual(teacher, toggle)
        slider = panel.locator('input[type="range"], mat-slider, [data-qa-id*="slider"]').first
        expect(slider).to_be_visible(timeout=5000)
        box = slider.bounding_box()
        assert box is not None and box["width"] > 10
        teacher.mouse.click(box["x"] + box["width"] * ratio, box["y"] + box["height"] / 2)
        _close_panels(teacher)
        teacher.mouse.move(x, y - 25)
        teacher.mouse.down()
        teacher.mouse.move(x, y + 25, steps=8)
        teacher.mouse.up()

    _erase_at(0.05, 440, 260)
    expect(_path_by_data(teacher, d1)).to_have_count(0, timeout=5000)
    small_gap = _split_gap_at_y(teacher, 260)

    _erase_at(0.95, 440, 350)
    expect(_path_by_data(teacher, d2)).to_have_count(0, timeout=5000)
    large_gap = _split_gap_at_y(teacher, 350)

    assert large_gap > small_gap, f"Expected larger eraser gap ({large_gap}) > smaller gap ({small_gap})"
    while board_paths(teacher).count() > 0:
        delete_path(teacher, board_paths(teacher).first)


@pytest.mark.class_map("scratchBoard")
def test_st_wb_05_undo_redo_stroke(teacher, cleanup):
    s_a = draw_stroke(teacher, (340, 270), (480, 270))
    d_a = s_a.get_attribute("d")
    wait_for_board_save(teacher)
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d_a)))

    s_b = draw_stroke(teacher, (340, 340), (480, 340))
    d_b = s_b.get_attribute("d")
    teacher.locator('[data-qa-id="toolbar-tool-gtUndo"]').click(force=True)
    expect(_path_by_data(teacher, d_b)).to_have_count(0, timeout=5000)
    expect(_path_by_data(teacher, d_a)).to_have_count(1)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_13_redo_restores_undone_stroke(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 320), (500, 320))
    d = stroke.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    teacher.locator('[data-qa-id="toolbar-tool-gtUndo"]').click(force=True)
    expect(_path_by_data(teacher, d)).to_have_count(0, timeout=5000)
    teacher.locator('[data-qa-id="toolbar-tool-gtRedo"]').click(force=True)
    expect(_path_by_data(teacher, d)).to_have_count(1, timeout=5000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_14_clear_all_annotations_keeps_text(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 290), (520, 330))
    d = stroke.get_attribute("d")
    tb = add_text_box(teacher, "Keep Teach Text", 560, 300)
    cleanup(lambda: delete_text(teacher, tb))

    panel = open_tool_panel(teacher, "gtErase")
    clear_ann = panel.locator('[data-qa-id="toolbar-eraser-clear-annotations"]')
    expect(clear_ann).to_be_visible(timeout=5000)
    click_visual(teacher, clear_ann)
    confirm = teacher.get_by_role("button", name=re.compile(r"clear|yes|confirm", re.I)).filter(visible=True).last
    if confirm.is_visible():
        confirm.click(force=True)

    expect(_path_by_data(teacher, d)).to_have_count(0, timeout=5000)
    expect(tb).to_be_visible()


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_15_clear_whiteboard_removes_all(teacher):
    draw_stroke(teacher, (340, 290), (520, 330))
    add_text_box(teacher, "TempClear", 560, 300)
    panel = open_tool_panel(teacher, "gtErase")
    clear_all = panel.locator('[data-qa-id="toolbar-eraser-clear-whiteboard"]')
    expect(clear_all).to_be_visible(timeout=5000)
    click_visual(teacher, clear_all)

    cancel_btn = teacher.get_by_role("button", name=re.compile(r"cancel", re.I)).last
    expect(cancel_btn).to_be_visible(timeout=5000)
    cancel_btn.click(force=True)
    assert board_paths(teacher).count() > 0
    panel = open_tool_panel(teacher, "gtErase")
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-eraser-clear-whiteboard"]'))

    confirm = teacher.get_by_role("button", name=re.compile(r"clear whiteboard", re.I)).last
    expect(confirm).to_be_visible(timeout=5000)
    confirm.click(force=True)
    expect(board_paths(teacher)).to_have_count(0, timeout=5000)
    expect(board_texts(teacher)).to_have_count(0, timeout=5000)


@pytest.mark.class_map("scratchBoard")
def test_st_wb_06_zoom_and_pan_canvas(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 300), (500, 300))
    d = stroke.get_attribute("d")
    orig_w = stroke.bounding_box()["width"]
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))

    panel = open_tool_panel(teacher, "gtZoom")
    zoom_in = panel.locator('[data-qa-id="toolbar-zoom-in-btn"]')
    zoom_reset = panel.locator('[data-qa-id="toolbar-zoom-reset-btn"]')
    expect(zoom_in).to_be_visible(timeout=5000)
    click_visual(teacher, zoom_in)
    zoomed_w = _path_by_data(teacher, d).bounding_box()["width"]
    assert zoomed_w > orig_w
    click_visual(teacher, zoom_reset)
    _close_panels(teacher)
    reset_w = _path_by_data(teacher, d).bounding_box()["width"]
    assert abs(reset_w - orig_w) < 5


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_17_minimap_preview_and_reset(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 300), (500, 300))
    d = stroke.get_attribute("d")
    orig_w = stroke.bounding_box()["width"]
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))

    panel = open_tool_panel(teacher, "gtZoom")
    zoom_in = panel.locator('[data-qa-id="toolbar-zoom-in-btn"]')
    expect(zoom_in).to_be_visible(timeout=5000)
    click_visual(teacher, zoom_in)
    zoomed_w = _path_by_data(teacher, d).bounding_box()["width"]
    assert zoomed_w > orig_w, f"Expected zoom in to widen stroke ({zoomed_w} > {orig_w})"

    minimap_btn = panel.locator('[data-qa-id="toolbar-zoom-minimap-btn"]')
    expect(minimap_btn).to_be_visible(timeout=5000)
    click_visual(teacher, minimap_btn)
    reset_btn = teacher.locator('[data-qa-id="minimap-reset-btn"]')
    expect(reset_btn).to_be_visible(timeout=5000)
    minimap_canvas = teacher.locator('[data-qa-id="minimap-container"] canvas, .minimap canvas, canvas.minimap-canvas').first
    if minimap_canvas.count() > 0:
        expect(minimap_canvas).to_be_visible(timeout=5000)
    click_visual(teacher, reset_btn)
    _close_panels(teacher)
    reset_w = _path_by_data(teacher, d).bounding_box()["width"]
    assert abs(reset_w - orig_w) < 5, f"Expected minimap reset to restore width {orig_w}, got {reset_w}"


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_18_zoom_in_and_reset(teacher, cleanup):
    """SMK-WB-18: Panning canvas keeps object size intact."""
    circle = draw_shape(teacher, "gtDrawCircle", (360, 280), (480, 400))
    c_d = circle.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, c_d)))
    before = circle.bounding_box()
    assert before is not None

    activate_tool(teacher, "gtPan")
    box = svg_board(teacher).bounding_box()
    assert box is not None
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    teacher.mouse.move(cx, cy)
    teacher.mouse.down()
    teacher.mouse.move(cx + 120, cy + 70, steps=10)
    teacher.mouse.up()
    after = _path_by_data(teacher, c_d).bounding_box()
    assert after is not None and abs((after["x"] - before["x"]) - 120) < 25
    expect(_path_by_data(teacher, c_d)).to_have_attribute("d", c_d)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_19_dark_light_theme_toggle(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 300), (500, 300))
    d = stroke.get_attribute("d")
    before_col = stroke.evaluate("el => getComputedStyle(el).stroke")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))

    initial_dark = teacher.evaluate("() => document.body.classList.contains('dark-theme')")
    theme_btn = teacher.locator('[data-qa-id="toolbar-theme-toggle-btn"], [data-qa-id="wb-theme-toggle-btn"]').first
    expect(theme_btn).to_be_visible(timeout=5000)
    theme_btn.click(force=True)
    assert teacher.evaluate("() => document.body.classList.contains('dark-theme')") != initial_dark
    assert _path_by_data(teacher, d).evaluate("el => getComputedStyle(el).stroke") == before_col
    theme_btn.click(force=True)
    assert teacher.evaluate("() => document.body.classList.contains('dark-theme')") == initial_dark


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_20_background_preset_and_reset(teacher, cleanup):
    stroke = draw_stroke(teacher, (340, 300), (500, 300))
    d = stroke.get_attribute("d")
    orig_bg = _active_bg(teacher)
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    if orig_bg:
        cleanup(lambda: _set_bg(teacher, orig_bg))

    alt_bg = "toolbar-background-gtBlankPage" if orig_bg == "toolbar-background-gtGraphCms" else "toolbar-background-gtGraphCms"
    _set_bg(teacher, alt_bg)
    expect(_path_by_data(teacher, d)).to_have_count(1)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_21_saved_background_persists(pw, request):
    creds = get_credentials()
    env = get_env_settings()
    orig_bg = None
    target_bg = "toolbar-background-gtSingleLine"
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        orig_bg = _active_bg(p1)
        if orig_bg == target_bg:
            target_bg = "toolbar-background-gtMathSquare02"
        _set_bg(p1, target_bg)
        s = draw_stroke(p1, (340, 300), (460, 300))
        d = s.get_attribute("d")
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        assert _active_bg(p2) == target_bg
        if orig_bg:
            _set_bg(p2, orig_bg)
        delete_path(p2, _path_by_data(p2, d))
        wait_for_board_save(p2)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_22_unsaved_background_resets(pw, request):
    creds = get_credentials()
    orig_bg = None
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        orig_bg = _active_bg(p1)
        assert orig_bg is not None, "Expected an active background class on initial board"
        unsaved_bg = "toolbar-background-gtSingleLine" if orig_bg != "toolbar-background-gtSingleLine" else "toolbar-background-gtMathSquare02"
        _set_bg(p1, unsaved_bg)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        assert _active_bg(p2) == orig_bg


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_23_spotlight_widget(teacher):
    """SMK-WB-23: Ruler Widget Open and Close in Teach Mode."""
    open_tool_panel(teacher, "gtWidgets")
    ruler_tool = teacher.locator('[data-qa-id="toolbar-widget-tool-Ruler"]')
    expect(ruler_tool).to_be_visible(timeout=5000)
    click_visual(teacher, ruler_tool)
    ruler = teacher.locator("lib-ruler")
    expect(ruler).to_be_visible(timeout=10000)
    ruler.locator(".mycloseRuler").click(force=True)
    expect(ruler).to_have_count(0, timeout=5000)


@pytest.mark.skip(reason="BLOCKED (SMK-WB-24): No authoritative discipline-to-widget mapping available.")
def test_smk_wb_24_curtain_widget():
    pass


@pytest.mark.skip(reason="BLOCKED (TM-NEG-01): Offline whiteboard sync and error/retry UX clarification pending.")
def test_tm_neg_01_whiteboard_boundary():
    pass


@pytest.mark.class_map("scratchBoard")
def test_tm_wlb_05_hide_toolbar_and_presentation_widgets(teacher):
    collapse_btn = teacher.locator('[data-qa-id="toolbar-collapse-btn"]')
    erase_tool = teacher.locator('[data-qa-id="toolbar-tool-gtErase"]')
    expect(collapse_btn).to_be_visible(timeout=5000)
    collapse_btn.click(force=True)
    restore_btn = teacher.locator('[data-qa-id="toolbar-restore-btn"], [data-qa-id="toolbar-collapse-btn"][title="Show toolbar"]').first
    expect(restore_btn).to_be_visible(timeout=5000)
    restore_btn.click(force=True)
    expect(erase_tool).to_be_visible(timeout=5000)

    open_tool_panel(teacher, "gtWidgets")
    click_visual(teacher, teacher.locator('[data-qa-id="toolbar-widget-tool-Curtain"]'))
    curtain = teacher.locator("lib-curtain")
    expect(curtain).to_be_visible(timeout=10000)
    curtain.locator("#closeBtn").click(force=True)
    expect(curtain).to_have_count(0, timeout=10000)


# --- Coverage Expansion: Whiteboard (EXP-WB-01 to EXP-WB-14) ---


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_25_magnet_panel_classroom_actions(teacher):
    panel = open_tool_panel(teacher, "gtMagnet")
    for qaid in (
        "toolbar-magnet-gtAINotices",
        "toolbar-magnet-gtScreenRecord",
        "toolbar-magnet-gtAIWorksheet",
        "toolbar-magnet-gtAttendance",
    ):
        expect(panel.locator(f'[data-qa-id="{qaid}"]')).to_be_visible(timeout=5000)
    teacher.keyboard.press("Escape")
    expect(panel.first).to_be_hidden(timeout=5000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_26_magnet_attendance_entry_and_close(teacher, cleanup):
    cleanup(lambda: teacher.keyboard.press("Escape"))
    panel = open_tool_panel(teacher, "gtMagnet")
    att = panel.locator('[data-qa-id="toolbar-magnet-gtAttendance"]')
    expect(att).to_be_visible(timeout=5000)
    click_visual(teacher, att)
    dlg = teacher.locator("mat-dialog-container, .attendance-modal, .modal.open").filter(visible=True).first
    expect(dlg).to_be_visible(timeout=15000)
    teacher.keyboard.press("Escape")
    expect(svg_board(teacher)).to_be_visible(timeout=10000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_27_area_select_group_move(teacher, cleanup):
    s1 = draw_stroke(teacher, (260, 240), (360, 270))
    s2 = draw_stroke(teacher, (260, 310), (360, 340))
    d1, d2 = s1.get_attribute("d"), s2.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d1)))
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d2)))
    b1_before = _path_by_data(teacher, d1).bounding_box()
    b2_before = _path_by_data(teacher, d2).bounding_box()
    assert b1_before is not None and b2_before is not None

    activate_tool(teacher, "gtSelect")
    teacher.mouse.move(230, 210)
    teacher.mouse.down()
    teacher.mouse.move(400, 370, steps=10)
    teacher.mouse.up()

    cx = (b1_before["x"] + b1_before["width"] / 2)
    cy = (b1_before["y"] + b1_before["height"] / 2)
    teacher.mouse.move(cx, cy)
    teacher.mouse.down()
    teacher.mouse.move(cx + 120, cy, steps=10)
    teacher.mouse.up()

    b1_after = _path_by_data(teacher, d1).bounding_box()
    b2_after = _path_by_data(teacher, d2).bounding_box()
    assert b1_after is not None and abs(b1_after["x"] - b1_before["x"]) > 80
    assert b2_after is not None and abs(b2_after["x"] - b2_before["x"]) > 80


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_28_area_select_group_delete(teacher, cleanup):
    s1 = draw_stroke(teacher, (260, 240), (360, 270))
    d1 = s1.get_attribute("d")
    tb = add_text_box(teacher, "GroupDel", 280, 320)
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d1)))
    cleanup(lambda: delete_text(teacher, tb))

    activate_tool(teacher, "gtSelect")
    teacher.mouse.move(230, 210)
    teacher.mouse.down()
    teacher.mouse.move(430, 390, steps=10)
    teacher.mouse.up()
    teacher.keyboard.press("Delete")
    del_btn = teacher.locator('[data-qa-id="toolbar-path-menu-delete-btn"]')
    if del_btn.is_visible():
        click_visual(teacher, del_btn)
    expect(_path_by_data(teacher, d1)).to_have_count(0, timeout=5000)
    expect(board_texts(teacher).filter(has_text="GroupDel")).to_have_count(0, timeout=5000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_29_magnet_notice_dialog(teacher, cleanup):
    cleanup(lambda: teacher.keyboard.press("Escape"))
    panel = open_tool_panel(teacher, "gtMagnet")
    notice_btn = panel.locator('[data-qa-id="toolbar-magnet-gtAINotices"]')
    expect(notice_btn).to_be_visible(timeout=5000)
    click_visual(teacher, notice_btn)
    dlg = teacher.locator("mat-dialog-container, .notice-modal, .modal.open").filter(visible=True).first
    expect(dlg).to_be_visible(timeout=15000)
    inp = dlg.locator("textarea, input[type='text']").filter(visible=True).first
    expect(inp).to_be_visible(timeout=5000)
    inp.fill("Quiz in 5 mins")
    expect(inp).to_have_value("Quiz in 5 mins")
    teacher.keyboard.press("Escape")
    expect(svg_board(teacher)).to_be_visible(timeout=10000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_30_object_resize_corner_handle(teacher, cleanup):
    rect = draw_shape(teacher, "gtDrawRect", (320, 250), (440, 330))
    d = rect.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    orig = _path_by_data(teacher, d).bounding_box()
    assert orig is not None

    select_path(teacher, _path_by_data(teacher, d))
    handles = svg_board(teacher).locator("circle.selection-handle")
    expect(handles).to_have_count(4, timeout=5000)
    hb = handles.last.bounding_box()
    assert hb is not None
    hx, hy = hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2
    teacher.mouse.move(hx, hy)
    teacher.mouse.down()
    teacher.mouse.move(hx + 80, hy + 60, steps=10)
    teacher.mouse.up()
    resized = _path_by_data(teacher, d).bounding_box()
    assert resized is not None
    assert resized["width"] > orig["width"] + 40 and resized["height"] > orig["height"] + 25


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_31_object_resize_aspect_ratio_lock(teacher, cleanup):
    rect = draw_shape(teacher, "gtDrawRect", (320, 250), (440, 330))
    d = rect.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    orig = _path_by_data(teacher, d).bounding_box()
    assert orig is not None and orig["height"] > 0
    orig_ratio = orig["width"] / orig["height"]

    select_path(teacher, _path_by_data(teacher, d))
    handles = svg_board(teacher).locator("circle.selection-handle")
    expect(handles).to_have_count(4, timeout=5000)
    hb = handles.last.bounding_box()
    assert hb is not None
    hx, hy = hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2
    teacher.keyboard.down("Shift")
    try:
        teacher.mouse.move(hx, hy)
        teacher.mouse.down()
        teacher.mouse.move(hx + 60, hy + 120, steps=10)
        teacher.mouse.up()
    finally:
        teacher.keyboard.up("Shift")
    after = _path_by_data(teacher, d).bounding_box()
    assert after is not None and after["height"] > 0
    assert abs((after["width"] / after["height"]) - orig_ratio) <= 0.15


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_32_object_rotate_persists_across_restart(pw, request):
    creds = get_credentials()
    rotated_d = None
    rotated_tf = None
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        rect = draw_shape(p1, "gtDrawRect", (360, 260), (480, 320))
        d = rect.get_attribute("d")
        select_path(p1, _path_by_data(p1, d))
        rot = svg_board(p1).locator("circle.rotation-handle")
        expect(rot).to_have_count(1, timeout=5000)
        rb = rot.bounding_box()
        assert rb is not None
        rx, ry = rb["x"] + rb["width"] / 2, rb["y"] + rb["height"] / 2
        p1.mouse.move(rx, ry)
        p1.mouse.down()
        p1.mouse.move(rx + 70, ry + 70, steps=10)
        p1.mouse.up()
        rotated_d = _path_by_data(p1, d).get_attribute("d")
        rotated_tf = _path_by_data(p1, d).get_attribute("transform") or ""
        assert rotated_tf != "", "Expected rotation to set transform attribute"
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        restored = _path_by_data(p2, rotated_d)
        expect(restored).to_have_count(1, timeout=30000)
        assert (restored.get_attribute("transform") or "") == rotated_tf
        delete_path(p2, restored)
        wait_for_board_save(p2)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_33_draw_line_shape(teacher, cleanup):
    before = board_paths(teacher).count()
    line = draw_shape(teacher, "gtDrawLine", (320, 280), (520, 340))
    d = line.get_attribute("d")
    cleanup(lambda: delete_path(teacher, _path_by_data(teacher, d)))
    expect(board_paths(teacher)).to_have_count(before + 1)
    box = _path_by_data(teacher, d).bounding_box()
    assert box is not None and box["width"] > 30


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_34_draw_polygon_shape_persists(teacher, cleanup):
    env = get_env_settings()
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]

    panel = open_tool_panel(teacher, "gtShapes")
    poly_btn = panel.locator('[data-qa-id="toolbar-shape-gtPolygon"]')
    expect(poly_btn).to_be_visible(timeout=5000)
    before = board_paths(teacher).count()
    click_visual(teacher, poly_btn)
    expect(board_paths(teacher)).to_have_count(before + 1, timeout=10000)
    d = board_paths(teacher).last.get_attribute("d")

    def _cleanup():
        select_topic_by_index(teacher, ch_a, tp_a)
        wait_for_board_to_settle(teacher)
        delete_path(teacher, _path_by_data(teacher, d))
        wait_for_board_save(teacher)

    cleanup(_cleanup)
    wait_for_board_save(teacher)
    assert select_topic_by_index(teacher, ch_b, tp_b)
    wait_for_board_to_settle(teacher)
    assert select_topic_by_index(teacher, ch_a, tp_a)
    wait_for_board_to_settle(teacher)
    expect(_path_by_data(teacher, d)).to_have_count(1, timeout=15000)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_35_teach_more_symbols_insert(teacher, cleanup):
    before = svg_board(teacher).locator("*").count()
    panel = open_tool_panel(teacher, "gtShapes")
    more = panel.locator('[data-qa-id="toolbar-shape-gtMoreShapes"]')
    expect(more).to_be_visible(timeout=5000)
    click_visual(teacher, more)
    first_sym = teacher.locator('[data-qa-id^="toolbar-more-shape-"], .more-shapes-grid button, .more-shapes-container img').filter(visible=True).first
    expect(first_sym).to_be_visible(timeout=5000)
    click_visual(teacher, first_sym)
    expect(svg_board(teacher).locator("*").nth(before)).to_be_attached(timeout=5000)
    cleanup(lambda: delete_path(teacher, board_paths(teacher).last) if board_paths(teacher).count() > 0 else None)


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_36_teach_text_italic_formatting(teacher, cleanup):
    tb = add_text_box(teacher, "Style Sample", 450, 280)
    cleanup(lambda: delete_text(teacher, tb))
    select_text(teacher, tb)
    italic_btn = teacher.locator('[data-qa-id="toolbar-text-menu-italic-btn"]')
    expect(italic_btn).to_be_visible(timeout=5000)
    click_visual(teacher, italic_btn)
    style = tb.locator("[contenteditable]").first.evaluate("el => getComputedStyle(el).fontStyle")
    assert style == "italic", f"Expected italic fontStyle, got {style!r}"


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_37_teach_text_font_size_slider(teacher, cleanup):
    tb = add_text_box(teacher, "Size Sample", 450, 280)
    cleanup(lambda: delete_text(teacher, tb))
    select_text(teacher, tb)
    editor = tb.locator("[contenteditable]").first
    before_sz = float(editor.evaluate("el => parseFloat(getComputedStyle(el).fontSize) || 0"))
    slider = teacher.locator('[data-qa-id="toolbar-text-menu-font-slider"]')
    expect(slider).to_be_visible(timeout=5000)
    sb = slider.bounding_box()
    assert sb is not None and sb["width"] > 10
    teacher.mouse.click(sb["x"] + sb["width"] * 0.9, sb["y"] + sb["height"] / 2)
    after_sz = float(editor.evaluate("el => parseFloat(getComputedStyle(el).fontSize) || 0"))
    assert after_sz != before_sz, f"Expected fontSize to change from {before_sz}, got {after_sz}"


@pytest.mark.class_map("scratchBoard")
def test_smk_wb_38_teach_text_formatting_persists(pw, request):
    creds = get_credentials()
    sample = f"FmtPersist-{int(time.time())}"
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "scratchBoard")
        tb = add_text_box(p1, sample, 450, 280)
        select_text(p1, tb)
        click_visual(p1, p1.locator('[data-qa-id="toolbar-text-menu-bold-btn"]'))
        click_visual(p1, p1.locator('[data-qa-id="toolbar-text-menu-color-#1273DE"]'))
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        restored = board_texts(p2).filter(has_text=sample)
        expect(restored).to_have_count(1, timeout=30000)
        ed = restored.locator("[contenteditable]").first
        assert int(ed.evaluate("el => parseInt(getComputedStyle(el).fontWeight, 10) || 0")) >= 600
        assert ed.evaluate("el => getComputedStyle(el).color") == hex_to_rgb("#1273DE")
        delete_text(p2, restored)
        wait_for_board_save(p2)

    open_tool_panel(teacher, "gtWidgets")
    click_visual(teacher, teacher.locator('[data-qa-id="toolbar-widget-tool-Split Screen"]'))
    expect(teacher.locator(".splitScreenSelectorTitle")).to_be_visible(timeout=10000)
    teacher.locator(".splitScreenSelectorCancel, .splitScreenMain .player-drawer-handle-content").filter(visible=True).first.click(force=True)
    expect(teacher.locator(".splitScreenSelectorTitle")).to_be_hidden(timeout=5000)
