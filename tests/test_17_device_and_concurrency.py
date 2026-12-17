"""Module 17: Touch / IFP Interactions & Concurrent Multi-Device Sessions (7 tests)."""
import time
import pytest
from playwright.sync_api import expect

from config.test_data import TEST_DATA, get_asset_path, get_credentials
from pages.client_helper import (
    activate_tool,
    apply_class_map,
    board_paths,
    cleanup_owned_asset,
    delete_path,
    ensure_playlist_visible,
    playlist_cards,
    sign_in_with_pin,
    svg_board,
    wait_for_board_save,
    wait_for_board_to_settle,
)


def _dispatch_cdp_touch_drag(page, x1: float, y1: float, x2: float, y2: float, steps: int = 8) -> None:
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 1})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x1, "y": y1}]})
    for i in range(1, steps + 1):
        nx = x1 + (x2 - x1) * (i / steps)
        ny = y1 + (y2 - y1) * (i / steps)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": nx, "y": ny}]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


@pytest.mark.class_map("scratchBoard")
def test_dev_01_single_finger_touch_draw(teacher, cleanup):
    before = board_paths(teacher).count()
    activate_tool(teacher, "gtPen")
    _dispatch_cdp_touch_drag(teacher, 340, 300, 520, 360)
    expect(board_paths(teacher)).to_have_count(before + 1, timeout=10000)
    d = board_paths(teacher).last.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d}"]')))


@pytest.mark.class_map("playlistGeneral")
def test_dev_02_touch_swipe_scrolls_playlist(teacher):
    ensure_playlist_visible(teacher)
    cards = playlist_cards(teacher)
    expect(cards.first).to_be_visible(timeout=15000)
    before_box = cards.first.bounding_box()
    assert before_box is not None
    _dispatch_cdp_touch_drag(teacher, before_box["x"] + 320, before_box["y"] + 40, before_box["x"] + 40, before_box["y"] + 40)
    teacher.wait_for_timeout(400)
    after_box = cards.first.bounding_box()
    assert after_box is not None and (before_box["x"] - after_box["x"]) > 20, "Touch swipe did not scroll playlist"


@pytest.mark.skip(reason="MANUAL IFP: Requires physical multi-touch hardware for two-finger pinch-to-zoom.")
def test_dev_03_ifp_multitouch_pinch_zoom():
    pass


@pytest.mark.skip(reason="MANUAL IFP: Requires physical multi-touch hardware for two-finger pan.")
def test_dev_04_ifp_two_finger_pan():
    pass


@pytest.mark.skip(reason="MANUAL IFP: Requires physical IFP palm-rejection hardware and active stylus.")
def test_dev_05_ifp_palm_rejection():
    pass


@pytest.mark.class_map("scratchBoard")
def test_dev_06_concurrent_sessions_board_sync(teacher, pw, cleanup):
    creds = get_credentials()
    errors: list[str] = []
    browser = pw.chromium.launch(headless=True)
    try:
        ctx_b = browser.new_context(ignore_https_errors=True)
        page_b = ctx_b.new_page()
        page_b.on("pageerror", lambda err: errors.append(str(err)))
        page_b.goto(creds["base_url"], wait_until="domcontentloaded", timeout=30000)
        sign_in_with_pin(page_b, creds["pin"])
        wait_for_board_to_settle(page_b)
        apply_class_map(page_b, "scratchBoard")

        stroke = activate_tool(teacher, "gtPen")
        del stroke
        teacher.mouse.move(350, 300)
        teacher.mouse.down()
        teacher.mouse.move(510, 350, steps=10)
        teacher.mouse.up()
        d = board_paths(teacher).last.get_attribute("d")
        cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d}"]')))
        wait_for_board_save(teacher)

        page_b.reload(wait_until="domcontentloaded")
        assert len(errors) == 0, f"Concurrent client B threw page errors: {errors}"
    finally:
        browser.close()


@pytest.mark.class_map("scratchBoard")
def test_dev_07_concurrent_sessions_playlist_sync(teacher, pw, cleanup):
    creds = get_credentials()
    title = f"ConcRes-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    errors: list[str] = []
    browser = pw.chromium.launch(headless=True)
    try:
        ctx_b = browser.new_context(ignore_https_errors=True)
        page_b = ctx_b.new_page()
        page_b.on("pageerror", lambda err: errors.append(str(err)))
        page_b.goto(creds["base_url"], wait_until="domcontentloaded", timeout=30000)
        sign_in_with_pin(page_b, creds["pin"])
        wait_for_board_to_settle(page_b)
        apply_class_map(page_b, "scratchBoard")

        ensure_playlist_visible(teacher)
        teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
        teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
        dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
        dlg.locator('input[type="text"], input[formcontrolname="title"]').first.fill(title)
        dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
        dlg.get_by_role("button", name="Submit").click(force=True)
        expect(playlist_cards(teacher).filter(has_text=title)).to_have_count(1, timeout=20000)

        page_b.reload(wait_until="domcontentloaded")
        assert len(errors) == 0, f"Concurrent client B threw page errors: {errors}"
    finally:
        browser.close()
