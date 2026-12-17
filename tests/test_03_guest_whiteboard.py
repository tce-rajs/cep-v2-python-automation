"""Module 3: Without Login - Guest Whiteboard (12 tests)."""
import re
from playwright.sync_api import expect

from pages.client_helper import (
    add_text_box,
    board_paths,
    board_texts,
    click_visual,
    delete_path,
    delete_text,
    draw_shape,
    draw_stroke,
    expect_guest_mode,
    hex_to_rgb,
    open_tool_panel,
    select_path,
    select_text,
    svg_board,
    wait_for_board_to_settle,
)
from utils.app_launcher import launch_electron_client


def _path_by_data(page, d: str):
    return svg_board(page).locator(f'path[d="{d}"]')


def test_st_wlb_01_pen_drawing_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    before = board_paths(guest_page).count()
    stroke = draw_stroke(guest_page, (320, 300), (560, 300))
    expect(board_paths(guest_page)).to_have_count(before + 1)
    box = stroke.bounding_box()
    assert box is not None and box["width"] > 180


def test_smk_wlb_04_rectangle_drawing_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    before = board_paths(guest_page).count()
    rect = draw_shape(guest_page, "gtDrawRect", (420, 300), (580, 410))
    expect(board_paths(guest_page)).to_have_count(before + 1)
    box = rect.bounding_box()
    assert box is not None and box["width"] > 100 and box["height"] > 70


def test_smk_wlb_05_more_symbols_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    before = svg_board(guest_page).locator("*").count()
    panel = open_tool_panel(guest_page, "gtShapes")
    more = panel.locator('[data-qa-id="toolbar-shape-gtMoreShapes"]')
    click_visual(guest_page, more)
    first_symbol = guest_page.locator('[data-qa-id^="toolbar-advance-shape-"]').first
    expect(first_symbol).to_be_visible(timeout=5000)
    click_visual(guest_page, first_symbol)
    box = svg_board(guest_page).bounding_box()
    assert box is not None
    guest_page.mouse.click(box["x"] + 760, box["y"] + 420)
    expect(svg_board(guest_page).locator("*").nth(before)).to_be_attached(timeout=5000)


def test_st_wlb_02_text_box_entry_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    tb = add_text_box(guest_page, "Smoke", 620, 300)
    expect(tb).to_contain_text("Smoke")


def test_smk_wlb_07_text_box_formatting_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    created = add_text_box(guest_page, "Format sample", 600, 300)
    select_text(guest_page, created)

    bold_btn = guest_page.locator('[data-qa-id="toolbar-text-menu-bold-btn"]')
    expect(bold_btn).to_be_visible(timeout=5000)
    click_visual(guest_page, bold_btn)
    editor = created.locator('[contenteditable]').first
    weight = editor.evaluate("el => parseInt(getComputedStyle(el).fontWeight, 10) || 0")
    assert weight >= 600, f"Expected bold fontWeight >= 600, got {weight}"

    font_sel = guest_page.locator('[data-qa-id="toolbar-text-menu-font-select"]')
    expect(font_sel).to_be_visible(timeout=5000)
    options = font_sel.locator("option")
    assert options.count() > 1, "Expected at least 2 font options in text menu"
    val = options.nth(1).get_attribute("value") or options.nth(1).inner_text().strip()
    font_sel.select_option(index=1)
    fam = editor.evaluate("el => getComputedStyle(el).fontFamily.toLowerCase().replace(/['\"]/g, '')")
    expected_font = val.split(",")[0].strip().lower().replace('"', "").replace("'", "")
    assert expected_font in fam, f"Expected font {expected_font!r} in {fam!r}"

    color_btn = guest_page.locator('[data-qa-id^="toolbar-text-menu-color-"]').filter(visible=True).nth(2)
    expect(color_btn).to_be_visible(timeout=5000)
    qa_id = color_btn.get_attribute("data-qa-id") or ""
    hex_col = qa_id.split("toolbar-text-menu-color-")[-1]
    assert hex_col.startswith("#"), f"Expected hex colour in data-qa-id, got {qa_id!r}"
    click_visual(guest_page, color_btn)
    actual_col = editor.evaluate("el => getComputedStyle(el).color")
    assert actual_col == hex_to_rgb(hex_col), f"Expected {hex_to_rgb(hex_col)}, got {actual_col}"


def test_smk_wlb_15_clear_all_annotations_guest_mode(guest_page):
    expect_guest_mode(guest_page)
    draw_stroke(guest_page, (250, 260), (420, 260))
    draw_shape(guest_page, "gtDrawCircle", (250, 340), (380, 460))
    add_text_box(guest_page, "Hello", 720, 300)
    assert board_paths(guest_page).count() > 0
    assert board_texts(guest_page).count() > 0

    panel = open_tool_panel(guest_page, "gtErase")
    clear_all = panel.locator('[data-qa-id="toolbar-eraser-clear-whiteboard"]')
    expect(clear_all).to_be_visible(timeout=5000)
    click_visual(guest_page, clear_all)
    confirm = guest_page.get_by_role("button", name=re.compile(r"clear whiteboard", re.I)).last
    if confirm.is_visible():
        confirm.click(force=True)
    expect(board_paths(guest_page)).to_have_count(0, timeout=5000)
    expect(board_texts(guest_page)).to_have_count(0, timeout=5000)


def test_smk_wlb_19_clear_whiteboard_guest_mode(guest_page):
    """SMK-WLB-19: Verify Clock Widget Open and Close in Guest Mode."""
    expect_guest_mode(guest_page)
    open_tool_panel(guest_page, "gtWidgets")
    clock_tool = guest_page.locator('[data-qa-id="toolbar-widget-tool-Clock"]')
    expect(clock_tool).to_be_visible(timeout=5000)
    click_visual(guest_page, clock_tool)
    clock_widget = guest_page.locator("lib-clock")
    expect(clock_widget).to_be_visible(timeout=5000)
    clock_widget.locator(".mycloseClock").click(force=True)
    expect(clock_widget).to_have_count(0, timeout=5000)


def test_smk_wlb_20_background_preset_and_reset_guest_mode(guest_page):
    """SMK-WLB-20: Verify Magnet Tool Is Hidden in Guest Mode."""
    expect_guest_mode(guest_page)
    expect(guest_page.locator('[data-qa-id="toolbar-tool-gtSelect"]')).to_be_visible()
    expect(guest_page.locator('[data-qa-id="toolbar-tool-gtMagnet"]').filter(visible=True)).to_have_count(0)


def test_tm_wlb_01_protractor_widget_guest_mode(pw, request):
    """TM-WLB-01: Verify Client Restart Clears Guest Whiteboard."""
    with launch_electron_client(pw) as first_client:
        p1 = first_client.page
        request.node._active_page = p1
        expect_guest_mode(p1)
        assert board_paths(p1).count() == 0
        assert board_texts(p1).count() == 0
        draw_stroke(p1, (260, 280), (460, 280))
        add_text_box(p1, "TempGuest", 660, 280)
        assert board_paths(p1).count() > 0
        assert board_texts(p1).count() > 0

    with launch_electron_client(pw) as restarted_client:
        p2 = restarted_client.page
        request.node._active_page = p2
        expect_guest_mode(p2)
        wait_for_board_to_settle(p2)
        expect(board_paths(p2)).to_have_count(0)
        expect(board_texts(p2)).to_have_count(0)


def test_tm_wlb_02_scale_ruler_widget_guest_mode(guest_page):
    """TM-WLB-02: Verify Deleting Selected Objects in Guest Mode."""
    expect_guest_mode(guest_page)
    s1 = draw_stroke(guest_page, (240, 240), (420, 240))
    s1_d = s1.get_attribute("d")
    s2 = draw_stroke(guest_page, (240, 320), (420, 320))
    s2_d = s2.get_attribute("d")
    circle = draw_shape(guest_page, "gtDrawCircle", (240, 390), (370, 510))
    c_d = circle.get_attribute("d")
    tb = add_text_box(guest_page, "DeleteMe", 680, 280)

    delete_path(guest_page, _path_by_data(guest_page, s1_d))
    expect(_path_by_data(guest_page, s1_d)).to_have_count(0, timeout=5000)
    expect(_path_by_data(guest_page, s2_d)).to_have_count(1)

    delete_path(guest_page, _path_by_data(guest_page, c_d))
    expect(_path_by_data(guest_page, c_d)).to_have_count(0, timeout=5000)

    delete_text(guest_page, tb)
    expect(board_texts(guest_page)).to_have_count(0, timeout=5000)


def test_tm_wlb_03_compass_widget_guest_mode(guest_page):
    """TM-WLB-03: Verify Changing Selected Object Colours in Guest Mode."""
    expect_guest_mode(guest_page)
    s1 = draw_stroke(guest_page, (240, 240), (420, 240))
    s1_d = s1.get_attribute("d")
    s2 = draw_stroke(guest_page, (240, 320), (420, 320))
    s2_d = s2.get_attribute("d")
    s2_initial = _path_by_data(guest_page, s2_d).evaluate("el => getComputedStyle(el).stroke")
    circle = draw_shape(guest_page, "gtDrawCircle", (240, 390), (370, 510))
    c_d = circle.get_attribute("d")
    tb = add_text_box(guest_page, "ColorText", 680, 280)

    select_path(guest_page, _path_by_data(guest_page, s1_d))
    click_visual(guest_page, guest_page.locator('[data-qa-id="toolbar-path-menu-stroke-btn"]'))
    click_visual(guest_page, guest_page.locator('[data-qa-id="toolbar-path-menu-color-#1273DE"]'))
    assert _path_by_data(guest_page, s1_d).evaluate("el => getComputedStyle(el).stroke") == hex_to_rgb("#1273DE")
    assert _path_by_data(guest_page, s2_d).evaluate("el => getComputedStyle(el).stroke") == s2_initial

    select_path(guest_page, _path_by_data(guest_page, c_d))
    click_visual(guest_page, guest_page.locator('[data-qa-id="toolbar-path-menu-fill-btn"]'))
    click_visual(guest_page, guest_page.locator('[data-qa-id="toolbar-path-menu-color-#008B02"]'))
    assert _path_by_data(guest_page, c_d).evaluate("el => getComputedStyle(el).fill") == hex_to_rgb("#008B02")

    select_text(guest_page, tb)
    tcol = guest_page.locator('[data-qa-id^="toolbar-text-menu-color-"]').filter(visible=True).nth(3)
    expect(tcol).to_be_visible(timeout=5000)
    hex_col = (tcol.get_attribute("data-qa-id") or "").split("toolbar-text-menu-color-")[-1]
    assert hex_col.startswith("#"), f"Expected hex colour in data-qa-id, got {hex_col!r}"
    click_visual(guest_page, tcol)
    assert tb.locator("[contenteditable]").first.evaluate("el => getComputedStyle(el).color") == hex_to_rgb(hex_col)


def test_tm_wlb_04_graph_widget_guest_mode(guest_page):
    """TM-WLB-04: Verify Refreshing View Clears Guest Whiteboard."""
    expect_guest_mode(guest_page)
    assert board_paths(guest_page).count() == 0
    draw_stroke(guest_page, (260, 280), (460, 280))
    add_text_box(guest_page, "RefreshClear", 660, 280)
    assert board_paths(guest_page).count() > 0
    assert board_texts(guest_page).count() > 0

    guest_page.reload(wait_until="domcontentloaded")
    expect_guest_mode(guest_page)
    wait_for_board_to_settle(guest_page)
    expect(board_paths(guest_page)).to_have_count(0)
    expect(board_texts(guest_page)).to_have_count(0)
