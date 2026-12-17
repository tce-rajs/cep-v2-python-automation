"""Module 8: Teach - Worksheet Player & Uploaded PDF Annotation (9 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.test_data import TEST_DATA, get_asset_path
from pages.client_helper import (
    activate_tool,
    cleanup_owned_asset,
    click_visual,
    close_players,
    ensure_playlist_visible,
    open_tool_panel,
    playlist_cards,
    svg_board,
)


def _worksheet_card(page):
    return page.locator('[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="ic.Worksheet" i])').filter(
        has_text=re.compile(r"^\s*Arguments and Parameters\s*$", re.I)
    ).first


def _pdf_page(page):
    return page.locator("mat-dialog-container canvas, .pdfViewer .page canvas").filter(visible=True).first


def _current_page(page) -> str:
    active = page.locator("li.page-item.number-item.active, li.page-item.active").first
    if active.count() > 0:
        return re.sub(r"\s+", "", active.inner_text())
    return ""


def _page_numbers(page):
    return page.locator("li.page-item.number-item")


def _ink_ratio(page) -> float:
    canvas = _pdf_page(page)
    if canvas.count() == 0:
        return 0.0
    return canvas.evaluate(
        """c => {
            const ctx = c.getContext('2d');
            if (!ctx || !c.width || !c.height) return 0;
            const d = ctx.getImageData(0, 0, c.width, c.height).data;
            let nonWhite = 0;
            for (let i = 0; i < d.length; i += 16) {
                if (d[i] < 245 || d[i+1] < 245 || d[i+2] < 245) nonWhite++;
            }
            return nonWhite / (d.length / 16);
        }"""
    )


def _ensure_worksheet_open(page):
    ensure_playlist_visible(page)
    card = _worksheet_card(page)
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    dlg = page.locator("mat-dialog-container").filter(visible=True).last
    expect(dlg).to_be_visible(timeout=15000)
    deadline = time.time() + 20
    while time.time() < deadline:
        if _ink_ratio(page) > 0.005:
            return dlg
        page.wait_for_timeout(300)
    assert _ink_ratio(page) > 0.005, "Worksheet canvas did not render ink"
    return dlg


@pytest.mark.class_map("quizTopic")
def test_st_pdf_01_worksheet_opens_on_page_1(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    assert _ink_ratio(teacher) > 0.005
    assert _current_page(teacher) == "1"
    expect(_page_numbers(teacher)).to_have_count(3)


@pytest.mark.class_map("quizTopic")
def test_st_pdf_02_worksheet_next_and_previous_controls(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    teacher.locator("li.page-item.next-item button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*2\s*$"), timeout=10000)
    teacher.locator("li.page-item.previous-item button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*1\s*$"), timeout=10000)


@pytest.mark.class_map("quizTopic")
def test_smk_pdf_03_worksheet_direct_go_to_page(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    inp = teacher.locator(".quick-nav input").first
    inp.click(force=True)
    inp.fill("3")
    teacher.locator(".quick-nav .goBtn").first.click(force=True)
    expect(teacher.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*3\s*$"), timeout=10000)


@pytest.mark.class_map("quizTopic")
def test_smk_pdf_04_worksheet_zoom_in_and_out(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    start_w = _pdf_page(teacher).bounding_box()["width"]

    panel = open_tool_panel(teacher, "gtZoom")
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-in-btn"]'))
    zoomed_w = _pdf_page(teacher).bounding_box()["width"]
    assert zoomed_w > start_w * 1.1

    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-out-btn"]'))
    out_w = _pdf_page(teacher).bounding_box()["width"]
    assert out_w < zoomed_w * 0.95

    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-reset-btn"]'))
    reset_w = _pdf_page(teacher).bounding_box()["width"]
    assert start_w * 0.95 < reset_w < start_w * 1.05


@pytest.mark.class_map("quizTopic")
def test_smk_pdf_05_worksheet_view_orientation_toggle(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    toggle = teacher.locator(".portraitLandscapeToggleIcon").filter(visible=True).first
    expect(toggle).to_be_visible(timeout=5000)
    mode = lambda: "landscape" if "d-none" in (teacher.locator(".icon-landscape").first.get_attribute("class") or "") else "portrait"
    start_mode = mode()
    start_w = _pdf_page(teacher).bounding_box()["width"]

    toggle.click(force=True)
    assert mode() != start_mode
    assert _pdf_page(teacher).bounding_box()["width"] != start_w

    toggle.click(force=True)
    assert mode() == start_mode
    assert _pdf_page(teacher).bounding_box()["width"] == start_w


@pytest.mark.skip(reason="BLOCKED (ST-PDF-03): CR-06 answer-key screenshot for 'Arguments and Parameters' is pending.")
@pytest.mark.class_map("quizTopic")
def test_st_pdf_03_worksheet_pen_annotation_and_erase():
    pass


@pytest.mark.class_map("quizTopic")
def test_st_pdf_05_closing_and_reopening_worksheet(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)
    _ensure_worksheet_open(teacher)


@pytest.mark.class_map("quizTopic")
def test_tm_pdf_06_worksheet_print_leaves_close_responsive(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    _ensure_worksheet_open(teacher)
    print_btn = teacher.locator('button.printIcon.btn[title="Print"]').first
    expect(print_btn).to_be_visible(timeout=10000)
    with teacher.context.expect_page(timeout=15000) as preview_info:
        print_btn.click(force=True)
    preview = preview_info.value
    try:
        preview.wait_for_load_state("domcontentloaded", timeout=15000)
        viewer = preview.locator("pdf-viewer").first
        expect(viewer).to_be_visible(timeout=15000)
        expect(viewer).to_contain_text("/3", timeout=15000)
    finally:
        preview.close()

    close_icon = teacher.locator("mat-dialog-container button.wb-switch__close, mat-dialog-container .close-icon").filter(visible=True).first
    expect(close_icon).to_be_visible(timeout=10000)
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)


@pytest.mark.class_map("editableScience102")
def test_st_pdf_04_save_annotated_pdf_to_playlist(teacher, cleanup):
    title = f"PdfAnnot-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)

    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
    dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    dlg.locator('input[type="text"], input[formcontrolname*="title" i]').first.fill(title)
    dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["pdf_3page"]))
    dlg.get_by_role("button", name=re.compile(r"save|create|upload|submit", re.I)).first.click(force=True)

    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    card.first.dblclick(force=True)
    deadline = time.time() + 20
    while time.time() < deadline:
        if _ink_ratio(teacher) > 0.0005:
            break
        teacher.wait_for_timeout(300)
    assert _ink_ratio(teacher) > 0.0005

    base_ink = _ink_ratio(teacher)
    pen_panel = open_tool_panel(teacher, "gtPen")
    col = pen_panel.locator(".penColorOption").nth(1)
    if col.count() > 0:
        click_visual(teacher, col)
    teacher.mouse.move(620, 480)
    teacher.mouse.down()
    teacher.mouse.move(900, 540, steps=20)
    teacher.mouse.up()
    deadline = time.time() + 10
    while time.time() < deadline:
        if _ink_ratio(teacher) > base_ink:
            break
        teacher.wait_for_timeout(300)
    assert _ink_ratio(teacher) > base_ink, f"Expected PDF ink ratio to increase above {base_ink}"

    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)
    card.first.dblclick(force=True)
    expect(teacher.locator("mat-dialog-container").filter(visible=True).last).to_be_visible(timeout=15000)
    deadline = time.time() + 20
    while time.time() < deadline:
        if _ink_ratio(teacher) > base_ink:
            break
        teacher.wait_for_timeout(300)
    assert _ink_ratio(teacher) > base_ink, f"Expected saved PDF annotation ink (> {base_ink}) to persist after reopen"


@pytest.mark.class_map("editableScience102")
def test_smk_pdf_06_uploaded_pdf_pen_and_erase(teacher, cleanup):
    title = f"PdfErase-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)

    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
    dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    dlg.locator('input[type="text"], input[formcontrolname*="title" i]').first.fill(title)
    dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["pdf_3page"]))
    dlg.get_by_role("button", name=re.compile(r"save|create|upload|submit", re.I)).first.click(force=True)

    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    card.first.dblclick(force=True)
    deadline = time.time() + 20
    while time.time() < deadline:
        if _ink_ratio(teacher) > 0.0005:
            break
        teacher.wait_for_timeout(300)
    assert _ink_ratio(teacher) > 0.0005

    base_ink = _ink_ratio(teacher)
    pen_panel = open_tool_panel(teacher, "gtPen")
    col = pen_panel.locator(".penColorOption").nth(1)
    if col.count() > 0:
        click_visual(teacher, col)
    teacher.mouse.move(620, 480)
    teacher.mouse.down()
    teacher.mouse.move(900, 540, steps=20)
    teacher.mouse.up()
    deadline = time.time() + 10
    while time.time() < deadline:
        if _ink_ratio(teacher) > base_ink:
            break
        teacher.wait_for_timeout(300)
    drawn_ink = _ink_ratio(teacher)
    assert drawn_ink > base_ink, f"Expected PDF ink ratio to increase above {base_ink}"

    activate_tool(teacher, "gtErase")
    teacher.mouse.move(620, 480)
    teacher.mouse.down()
    teacher.mouse.move(900, 540, steps=20)
    teacher.mouse.up()
    teacher.wait_for_timeout(800)
    assert _ink_ratio(teacher) < drawn_ink, "Expected PDF eraser to reduce drawn annotation ink"
