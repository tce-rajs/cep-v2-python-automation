"""Module 6: Teach - Playlist (7 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import TEST_DATA, get_asset_path
from pages.client_helper import (
    apply_class_map,
    cleanup_owned_asset,
    close_players,
    close_playlist_options,
    ensure_playlist_visible,
    open_playlist_options,
    playlist_cards,
    select_class_by_ui,
    select_topic_by_index,
    settled_card_titles,
    svg_board,
)


def _card_types(page) -> list[str]:
    return playlist_cards(page).evaluate_all(
        """els => els.map(el =>
            (el.closest('[data-qa-id="playlist-quiz-card"]') && 'quiz') ||
            el.querySelector('img.type-icon')?.getAttribute('src') ||
            ''
        )"""
    )


def _is_pinned(page) -> bool:
    cls = page.locator('[data-qa-id="playlist-resource-nav-pin"] mat-icon').first.get_attribute("class") or ""
    return "strike-icon" in cls.split()


def test_st_pl_01_playlist_cards_show_titles_and_icons(teacher):
    assert select_class_by_ui(teacher, "Class 12", "A", "Physics")
    assert select_topic_by_index(teacher, 0, 0)
    ensure_playlist_visible(teacher)
    titles = settled_card_titles(teacher)
    assert len(titles) > 0
    types = _card_types(teacher)
    assert len(types) == len(titles)
    for title, ctype in zip(titles, types):
        assert title != "", "Playlist card has empty title"
        assert ctype != "", f"Playlist card {title!r} missing type icon"


def test_smk_pl_02_filter_playlist_by_resource_type(teacher, cleanup):
    assert select_class_by_ui(teacher, "Class 12", "A", "Physics")
    assert select_topic_by_index(teacher, 0, 1)
    ensure_playlist_visible(teacher)
    full_titles = settled_card_titles(teacher)
    full_types = _card_types(teacher)
    assert len(set(full_types)) >= 2

    def _restore_all():
        open_playlist_options(teacher)
        opts = teacher.locator('[data-qa-id="playlist-filter-menu-select"]')
        for i in range(opts.count()):
            if opts.nth(i).get_attribute("aria-selected") != "true":
                opts.nth(i).click()
        close_playlist_options(teacher)

    cleanup(_restore_all)
    open_playlist_options(teacher)
    opts = teacher.locator('[data-qa-id="playlist-filter-menu-select"]')
    opt_count = opts.count()
    verified_single = False
    for keep_idx in range(opt_count):
        open_playlist_options(teacher)
        for i in range(opt_count):
            sel = opts.nth(i).get_attribute("aria-selected") == "true"
            if (i == keep_idx) != sel:
                opts.nth(i).click()
        teacher.wait_for_timeout(800)
        filtered = _card_types(teacher)
        if 0 < len(filtered) < len(full_types):
            assert len(set(filtered)) == 1
            verified_single = True
            break
    assert verified_single, "Could not verify single-type playlist filter"
    _restore_all()
    assert settled_card_titles(teacher) == full_titles


@pytest.mark.xfail(reason="Known Defect (SMK-PL-03): Pinned playlist collapses when board is clicked.")
def test_smk_pl_03_pinned_playlist_stays_open_on_board_click(teacher, cleanup):
    ensure_playlist_visible(teacher)
    start_pinned = _is_pinned(teacher)
    pin_icon = teacher.locator('[data-qa-id="playlist-resource-nav-pin"]')
    if not start_pinned:
        pin_icon.click(force=True)
    assert _is_pinned(teacher)

    def _restore_pin():
        ensure_playlist_visible(teacher)
        if _is_pinned(teacher) != start_pinned:
            pin_icon.click(force=True)

    cleanup(_restore_pin)
    box = svg_board(teacher).bounding_box()
    assert box is not None
    teacher.mouse.click(box["x"] + box["width"] - 300, box["y"] + 200)
    teacher.wait_for_timeout(1500)
    expect(playlist_cards(teacher).first).to_be_in_viewport()


def test_smk_pl_04_horizontal_scrolling_on_playlist_strip(teacher):
    assert select_class_by_ui(teacher, "Class 12", "A", "Physics")
    assert select_topic_by_index(teacher, 0, 1)
    ensure_playlist_visible(teacher)
    settled_card_titles(teacher)
    first_card = playlist_cards(teacher).first
    before_box = first_card.bounding_box()
    assert before_box is not None

    teacher.mouse.move(before_box["x"] + 150, before_box["y"] + 40)
    teacher.mouse.wheel(300, 0)
    deadline = time.time() + 5
    while time.time() < deadline:
        after_box = first_card.bounding_box()
        if after_box and (before_box["x"] - after_box["x"]) > 20:
            return
        teacher.wait_for_timeout(200)
    after_box = first_card.bounding_box()
    assert after_box is not None and (before_box["x"] - after_box["x"]) > 20, "Playlist strip did not scroll horizontally"


def test_st_pl_02_remove_teacher_resource_via_playlist_edit(teacher, cleanup):
    env = get_env_settings()
    apply_class_map(teacher, "scratchBoard")
    ensure_playlist_visible(teacher)
    baseline = settled_card_titles(teacher)
    temp_title = f"AutoTmp-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, temp_title))

    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    create_action = teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first
    expect(create_action).to_be_visible(timeout=5000)
    create_action.click(force=True)
    dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    expect(dlg).to_be_visible(timeout=10000)
    dlg.locator('input[type="text"], input[formcontrolname*="title" i]').first.fill(temp_title)
    dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
    dlg.get_by_role("button", name=re.compile(r"save|create|upload|submit", re.I)).first.click(force=True)

    created_card = playlist_cards(teacher).filter(has_text=temp_title)
    expect(created_card).to_have_count(1, timeout=20000)

    # Remove the uploaded card via Playlist -> Options -> Edit -> Remove -> Finish Editing
    open_playlist_options(teacher)
    edit_btn = teacher.locator('[data-qa-id="playlist-filter-menu-edit-btn"]')
    expect(edit_btn).to_be_visible(timeout=5000)
    edit_btn.click(force=True)
    finish_btn = teacher.locator("button").filter(visible=True).filter(has_text=re.compile(r"finish editing", re.I)).last
    expect(finish_btn).to_be_visible(timeout=10000)

    remove_item = teacher.locator('[data-qa-id="playlist-asset-remove-btn"]').filter(visible=True).first
    confirm_btn = teacher.locator('[data-qa-id="playlist-asset-remove-confirm-btn"]').filter(visible=True).first
    for _ in range(3):
        if remove_item.is_visible() or confirm_btn.is_visible():
            break
        created_card.first.scroll_into_view_if_needed()
        created_card.first.hover()
        created_card.first.locator('[data-qa-id="playlist-asset-overflow-icon-btn"]').click(force=True)
        teacher.wait_for_timeout(400)

    assert remove_item.is_visible() or confirm_btn.is_visible(), "Expected asset remove menu or confirmation dialog to open"
    if remove_item.is_visible():
        remove_item.click(force=True)
    expect(confirm_btn).to_be_visible(timeout=5000)
    confirm_btn.click(force=True)
    expect(created_card).to_have_count(0, timeout=15000)
    finish_btn.click(force=True)
    expect(finish_btn).to_be_hidden(timeout=10000)

    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    assert select_topic_by_index(teacher, ch_b, tp_b)
    assert select_topic_by_index(teacher, ch_a, tp_a)
    expect(created_card).to_have_count(0, timeout=10000)
    assert settled_card_titles(teacher) == baseline


def test_smk_pl_06_cancelling_reset_playlist_keeps_cards(teacher, cleanup):
    ensure_playlist_visible(teacher)
    baseline = settled_card_titles(teacher)
    cleanup(lambda: close_playlist_options(teacher))
    open_playlist_options(teacher)
    teacher.locator('[data-qa-id="playlist-filter-menu-reset-btn"]').click()
    reset_q = teacher.get_by_text(re.compile(r"are you sure you want to reset your playlist", re.I))
    expect(reset_q).to_be_visible(timeout=5000)
    assert settled_card_titles(teacher) == baseline
    teacher.locator('[data-qa-id="playlist-filter-menu-cancel-btn"]:visible').first.click()
    expect(reset_q).to_be_hidden(timeout=5000)
    close_playlist_options(teacher)
    assert settled_card_titles(teacher) == baseline


def test_smk_pl_07_double_clicking_card_opens_single_player(teacher, cleanup):
    assert select_class_by_ui(teacher, "Class 12", "A", "Physics")
    assert select_topic_by_index(teacher, 0, 1)
    ensure_playlist_visible(teacher)
    cleanup(lambda: close_players(teacher))
    card = teacher.locator('[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="ic.Image" i])').first
    expect(card).to_have_count(1)
    card.dblclick(force=True)
    players = teacher.locator(".player.image-player, .player.weblink-player").filter(visible=True)
    expect(players.first).to_be_visible(timeout=15000)
    teacher.wait_for_timeout(2000)
    expect(players).to_have_count(1)


# --- Coverage Expansion: Playlist (EXP-PL-01, EXP-PL-02, EXP-PL-09, EXP-PL-10) ---


@pytest.mark.class_map("scratchBoard")
def test_smk_pl_08_playlist_edit_reorder_persists(teacher, cleanup):
    env = get_env_settings()
    ensure_playlist_visible(teacher)
    orig_titles = settled_card_titles(teacher)
    if len(orig_titles) < 2:
        pytest.skip("BLOCKED: scratchBoard needs >= 2 playlist cards for reorder verification")

    open_playlist_options(teacher)
    edit_btn = teacher.locator('[data-qa-id="playlist-filter-menu-edit-btn"]')
    expect(edit_btn).to_be_visible(timeout=5000)
    edit_btn.click(force=True)
    finish_btn = teacher.locator("button").filter(visible=True).filter(has_text=re.compile(r"finish editing", re.I)).last
    expect(finish_btn).to_be_visible(timeout=10000)

    c0 = playlist_cards(teacher).nth(0).bounding_box()
    c1 = playlist_cards(teacher).nth(1).bounding_box()
    assert c0 is not None and c1 is not None
    teacher.mouse.move(c0["x"] + c0["width"] / 2, c0["y"] + c0["height"] / 2)
    teacher.mouse.down()
    teacher.mouse.move(c1["x"] + c1["width"] * 0.85, c1["y"] + c1["height"] / 2, steps=12)
    teacher.mouse.up()
    finish_btn.click(force=True)
    expect(finish_btn).to_be_hidden(timeout=10000)

    reordered = settled_card_titles(teacher)
    assert sorted(reordered) == sorted(orig_titles) and reordered != orig_titles, "Expected card order to change after Edit drag"

    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    assert select_topic_by_index(teacher, ch_b, tp_b)
    assert select_topic_by_index(teacher, ch_a, tp_a)
    ensure_playlist_visible(teacher)
    assert settled_card_titles(teacher) == reordered


@pytest.mark.class_map("playlistGeneral")
def test_smk_pl_09_playlist_reorder_blocked_outside_edit(teacher):
    ensure_playlist_visible(teacher)
    orig_titles = settled_card_titles(teacher)
    assert len(orig_titles) >= 2
    c0 = playlist_cards(teacher).nth(0).bounding_box()
    c1 = playlist_cards(teacher).nth(1).bounding_box()
    assert c0 is not None and c1 is not None
    teacher.mouse.move(c0["x"] + c0["width"] / 2, c0["y"] + c0["height"] / 2)
    teacher.mouse.down()
    teacher.mouse.move(c1["x"] + c1["width"] * 0.85, c1["y"] + c1["height"] / 2, steps=10)
    teacher.mouse.up()
    assert settled_card_titles(teacher) == orig_titles


@pytest.mark.class_map("playlistGeneral")
def test_smk_pl_10_confirm_reset_playlist_restores_cards(teacher, cleanup):
    ensure_playlist_visible(teacher)
    baseline = settled_card_titles(teacher)
    cleanup(lambda: close_playlist_options(teacher))
    open_playlist_options(teacher)
    boxes = teacher.locator('[data-qa-id="playlist-filter-menu-select"] input[type="checkbox"]:not([data-qa-id*="master" i])')
    assert boxes.count() >= 2
    for i in range(1, boxes.count()):
        if boxes.nth(i).is_checked():
            boxes.nth(i).uncheck(force=True)
    assert len(settled_card_titles(teacher)) < len(baseline)

    teacher.locator('[data-qa-id="playlist-filter-menu-reset-btn"]').click()
    confirm = teacher.locator('[data-qa-id="playlist-filter-menu-confirm-btn"], button:has-text("Reset"), button:has-text("Confirm")').filter(visible=True).last
    expect(confirm).to_be_visible(timeout=5000)
    confirm.click(force=True)
    close_playlist_options(teacher)
    assert settled_card_titles(teacher) == baseline


@pytest.mark.class_map("scratchBoard")
def test_smk_pl_11_confirm_reset_playlist_persists(teacher, cleanup):
    env = get_env_settings()
    ensure_playlist_visible(teacher)
    baseline = settled_card_titles(teacher)
    cleanup(lambda: close_playlist_options(teacher))
    open_playlist_options(teacher)
    boxes = teacher.locator('[data-qa-id="playlist-filter-menu-select"] input[type="checkbox"]:not([data-qa-id*="master" i])')
    if boxes.count() >= 2 and boxes.nth(1).is_checked():
        boxes.nth(1).uncheck(force=True)
    teacher.locator('[data-qa-id="playlist-filter-menu-reset-btn"]').click()
    confirm = teacher.locator('[data-qa-id="playlist-filter-menu-confirm-btn"], button:has-text("Reset"), button:has-text("Confirm")').filter(visible=True).last
    expect(confirm).to_be_visible(timeout=5000)
    confirm.click(force=True)
    close_playlist_options(teacher)

    ch_b, tp_b = env["scratch_topic_b"][3], env["scratch_topic_b"][4]
    ch_a, tp_a = env["scratch_topic_a"][3], env["scratch_topic_a"][4]
    assert select_topic_by_index(teacher, ch_b, tp_b)
    assert select_topic_by_index(teacher, ch_a, tp_a)
    ensure_playlist_visible(teacher)
    assert settled_card_titles(teacher) == baseline
