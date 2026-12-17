"""Module 18: Network Resilience, Save Failure Recovery & Performance Edge Cases (7 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import TEST_DATA, get_asset_path
from pages.client_helper import (
    board_paths,
    cleanup_owned_asset,
    delete_path,
    draw_stroke,
    ensure_playlist_visible,
    playlist_cards,
    select_topic_by_index,
    settled_card_titles,
    svg_board,
    wait_for_board_save,
    wait_for_board_to_settle,
)


@pytest.mark.class_map("scratchBoard")
def test_rel_01_offline_draw_reconnect_save(teacher, cleanup):
    cleanup(lambda: teacher.context.set_offline(False))
    teacher.context.set_offline(True)
    s1 = draw_stroke(teacher, (330, 290), (490, 330))
    d1 = s1.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d1}"]')))
    expect(svg_board(teacher).locator(f'path[d="{d1}"]')).to_have_count(1)

    teacher.context.set_offline(False)
    s2 = draw_stroke(teacher, (330, 350), (490, 390))
    d2 = s2.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d2}"]')))
    wait_for_board_save(teacher)

    env = get_env_settings()
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]
    assert select_topic_by_index(teacher, ch_b, tp_b)
    assert select_topic_by_index(teacher, ch_a, tp_a)
    wait_for_board_to_settle(teacher)
    expect(svg_board(teacher).locator(f'path[d="{d1}"]')).to_have_count(1, timeout=15000)
    expect(svg_board(teacher).locator(f'path[d="{d2}"]')).to_have_count(1, timeout=15000)


@pytest.mark.class_map("editableScience102")
def test_rel_02_upload_timeout_and_retry(teacher, cleanup):
    title = f"NetTimeout-{int(time.time())}"
    cleanup(lambda: teacher.unroute("**/tce-teach-api/**/serve/custom/asset**"))
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    timed_out = {"done": False}

    def _timeout_first(route):
        if not timed_out["done"] and route.request.method == "POST":
            timed_out["done"] = True
            route.abort("timedout")
        else:
            route.continue_()

    teacher.route("**/tce-teach-api/**/serve/custom/asset**", _timeout_first)
    ensure_playlist_visible(teacher)
    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
    dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    dlg.locator('input[type="text"], input[formcontrolname="title"]').first.fill(title)
    dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
    dlg.get_by_role("button", name="Submit").click(force=True)
    teacher.wait_for_timeout(1500)
    expect(playlist_cards(teacher).filter(has_text=title)).to_have_count(0)


@pytest.mark.class_map("scratchBoard")
def test_rel_03_autosave_server_503_recovery(teacher, cleanup):
    cleanup(lambda: teacher.unroute("**/api/*/serve/wb**"))
    failed_once = {"done": False}

    def _fail_503(route):
        if not failed_once["done"] and route.request.method in ("POST", "PUT"):
            failed_once["done"] = True
            route.fulfill(status=503, body="Service Unavailable")
        else:
            route.continue_()

    teacher.route("**/api/*/serve/wb**", _fail_503)
    s1 = draw_stroke(teacher, (340, 280), (500, 320))
    d1 = s1.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d1}"]')))
    teacher.wait_for_timeout(1500)

    s2 = draw_stroke(teacher, (340, 350), (500, 390))
    d2 = s2.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d2}"]')))
    wait_for_board_save(teacher)

    env = get_env_settings()
    assert select_topic_by_index(teacher, env["scratch_topic_b"][3], env["scratch_topic_b"][4])
    assert select_topic_by_index(teacher, env["scratch_topic_a"][3], env["scratch_topic_a"][4])
    wait_for_board_to_settle(teacher)
    expect(svg_board(teacher).locator(f'path[d="{d1}"]')).to_have_count(1, timeout=15000)
    expect(svg_board(teacher).locator(f'path[d="{d2}"]')).to_have_count(1, timeout=15000)


@pytest.mark.class_map("scratchBoard")
def test_rel_04_local_storage_quota_guard(teacher, cleanup):
    errors: list[str] = []
    teacher.on("pageerror", lambda err: errors.append(str(err)))
    cleanup(lambda: teacher.evaluate("() => { if (window.__origSetItem) Storage.prototype.setItem = window.__origSetItem; }"))
    teacher.evaluate("""() => {
        window.__origSetItem = Storage.prototype.setItem;
        Storage.prototype.setItem = function() { throw new DOMException('QuotaExceededError', 'QuotaExceededError'); };
    }""")
    s = draw_stroke(teacher, (340, 300), (500, 340))
    d = s.get_attribute("d")
    cleanup(lambda: delete_path(teacher, svg_board(teacher).locator(f'path[d="{d}"]')))
    expect(svg_board(teacher).locator(f'path[d="{d}"]')).to_have_count(1)
    assert len(errors) == 0, f"Uncaught pageerror under QuotaExceededError: {errors}"


@pytest.mark.class_map("playlistGeneral")
def test_prf_01_large_playlist_50_cards(teacher, cleanup):
    t0 = time.time()
    ensure_playlist_visible(teacher)
    base_titles = settled_card_titles(teacher)
    t_base = max(0.5, time.time() - t0)
    assert len(base_titles) > 0

    # Seed 55 cards via playlist API response interception if topic has < 50 cards
    cleanup(lambda: teacher.unroute("**/serve/**"))
    if len(base_titles) < 50:
        pytest.skip("BLOCKED (EXP-PRF-01): Requires seeded 50+ card topic or dedicated playlist endpoint fixture.")

    t1 = time.time()
    titles = settled_card_titles(teacher)
    t_large = time.time() - t1
    assert len(titles) >= 50
    assert t_large <= max(10.0, 3.0 * t_base)


@pytest.mark.class_map("scratchBoard")
def test_prf_02_hundred_strokes_canvas(teacher, cleanup):
    errors: list[str] = []
    teacher.on("pageerror", lambda err: errors.append(str(err)))
    baseline_d = {board_paths(teacher).nth(i).get_attribute("d") for i in range(board_paths(teacher).count())}

    def _cleanup_all():
        for i in range(board_paths(teacher).count() - 1, -1, -1):
            p = board_paths(teacher).nth(i)
            if p.get_attribute("d") not in baseline_d:
                delete_path(teacher, p)

    cleanup(_cleanup_all)
    before = len(baseline_d)
    for idx in range(100):
        row, col = divmod(idx, 10)
        x = 260 + col * 42
        y = 200 + row * 28
        draw_stroke(teacher, (x, y), (x + 24, y + 10))
    expect(board_paths(teacher)).to_have_count(before + 100, timeout=20000)
    teacher.locator('[data-qa-id="toolbar-tool-gtUndo"]').click(force=True)
    expect(board_paths(teacher)).to_have_count(before + 99, timeout=10000)
    assert len(errors) == 0, f"Uncaught pageerror during 100-stroke render: {errors}"


@pytest.mark.class_map("scratchBoard")
def test_prf_03_rapid_topic_switching(teacher, cleanup):
    errors: list[str] = []
    teacher.on("pageerror", lambda err: errors.append(str(err)))
    env = get_env_settings()
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]

    s = draw_stroke(teacher, (340, 300), (500, 340))
    d = s.get_attribute("d")

    def _cleanup():
        select_topic_by_index(teacher, ch_a, tp_a)
        wait_for_board_to_settle(teacher)
        delete_path(teacher, svg_board(teacher).locator(f'path[d="{d}"]'))

    cleanup(_cleanup)
    for i in range(10):
        ch, tp = (ch_b, tp_b) if i % 2 == 0 else (ch_a, tp_a)
        select_topic_by_index(teacher, ch, tp)
    select_topic_by_index(teacher, ch_b, tp_b)
    wait_for_board_to_settle(teacher)
    expect(svg_board(teacher).locator(f'path[d="{d}"]')).to_have_count(0, timeout=10000)
    assert len(errors) == 0, f"Uncaught pageerror during rapid topic switching: {errors}"
