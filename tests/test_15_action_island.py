"""Module 15: Teach - Action Island (12 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import TEST_DATA, get_asset_path
from pages.client_helper import (
    cleanup_owned_asset,
    delete_path,
    draw_stroke,
    ensure_playlist_visible,
    playlist_cards,
    wait_for_board_save,
)


def _require_action_island():
    if not get_env_settings().get("supports_action_island", False):
        pytest.skip("Action Island is not enabled on this server build")


def _slot(page):
    return page.locator('[data-qa-id="playlist-drawer-btn"]')


def _island(page):
    return _slot(page).locator(".wb-island")


def _island_text(page):
    return _slot(page).locator(".wb-island__text")


def _drawer(page):
    return page.locator('[data-qa-id="playlist-drawer"]')


def _is_playlist_open(page) -> bool:
    return not _drawer(page).evaluate("el => el.classList.contains('hidden')")


def _set_playlist_open(page, should_open: bool) -> None:
    if _is_playlist_open(page) == should_open:
        return
    _slot(page).click(force=True)
    deadline = time.time() + 5
    while time.time() < deadline:
        if _is_playlist_open(page) == should_open:
            return
        page.wait_for_timeout(150)
    assert _is_playlist_open(page) == should_open


def _expect_idle_handle(page):
    expect(_slot(page)).to_be_visible(timeout=15000)
    expect(_slot(page)).to_have_class(re.compile(r"\bwb-island-slot--idle\b"))
    expect(_island(page)).to_have_class(re.compile(r"\bwb-island--handle\b"))
    box = _island(page).bounding_box()
    assert box is not None and box["width"] >= 60 and box["height"] <= 12


@pytest.mark.class_map("editableScience102")
def test_island_01_handle_tap_drag_and_idle(teacher, cleanup):
    _require_action_island()
    cleanup(lambda: _set_playlist_open(teacher, True))
    _expect_idle_handle(teacher)
    expect(_slot(teacher).locator(".wb-island__inner")).not_to_have_class(re.compile(r"\bwb-island__inner--on\b"))

    _slot(teacher).click(force=True)
    assert not _is_playlist_open(teacher)
    _expect_idle_handle(teacher)
    _slot(teacher).click(force=True)
    assert _is_playlist_open(teacher)

    box = _slot(teacher).bounding_box()
    assert box is not None
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    teacher.mouse.move(cx, cy)
    teacher.mouse.down()
    teacher.mouse.move(cx, cy + 50, steps=8)
    teacher.mouse.up()
    assert not _is_playlist_open(teacher), "Expected downward drag on handle to close playlist"

    box2 = _slot(teacher).bounding_box()
    assert box2 is not None
    cx2, cy2 = box2["x"] + box2["width"] / 2, box2["y"] + box2["height"] / 2
    teacher.mouse.move(cx2, cy2)
    teacher.mouse.down()
    teacher.mouse.move(cx2, cy2 - 50, steps=8)
    teacher.mouse.up()
    assert _is_playlist_open(teacher), "Expected upward drag on handle to open playlist"


@pytest.mark.class_map("editableScience102")
def test_island_02_board_loading_threshold_and_progress(teacher, cleanup):
    _require_action_island()
    cleanup(lambda: teacher.unroute("**/api/*/serve/wb**"))
    _expect_idle_handle(teacher)

    from pages.client_helper import select_topic_by_index
    select_topic_by_index(teacher, 0, 0)
    expect(_slot(teacher)).not_to_contain_text(re.compile(r"Getting ready", re.I))

    def _delay_wb(route):
        time.sleep(1.3)
        route.continue_()

    teacher.route("**/api/*/serve/wb**", _delay_wb)
    select_topic_by_index(teacher, 0, 1)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Getting ready", re.I), timeout=10000)
    _expect_idle_handle(teacher)


@pytest.mark.class_map("scratchBoard")
def test_island_03_auto_save_status_and_no_countdown(teacher, cleanup):
    _require_action_island()
    cleanup(lambda: teacher.context.set_offline(False))
    cleanup(lambda: _set_playlist_open(teacher, True))
    expect(teacher.get_by_text(re.compile(r"Saving in \d+s", re.I))).to_have_count(0)
    _set_playlist_open(teacher, True)
    s = draw_stroke(teacher, (360, 300), (500, 350))
    cleanup(lambda: delete_path(teacher, s))
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Saving|Saved", re.I), timeout=15000)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Saved", re.I), timeout=20000)
    expect(_island(teacher)).to_have_class(re.compile(r"\bwb-island--ok\b"))
    wait_for_board_save(teacher)

    teacher.context.set_offline(True)
    s2 = draw_stroke(teacher, (360, 360), (500, 390))
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Not saved", re.I), timeout=15000)
    expect(_island(teacher)).to_have_class(re.compile(r"\bwb-island--bad\b"))
    teacher.context.set_offline(False)
    delete_path(teacher, s2)


@pytest.mark.class_map("scratchBoard")
def test_island_04_save_whiteboard_to_playlist_success(teacher, cleanup):
    _require_action_island()
    title = f"IslandWb-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: _set_playlist_open(teacher, True))
    _set_playlist_open(teacher, True)
    s = draw_stroke(teacher, (360, 310), (500, 360))
    cleanup(lambda: delete_path(teacher, s))

    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-whiteboard"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-whiteboard-save-playlist-btn"]').first.click(force=True)
    teacher.locator(".wb-save-dialog .wb-save-dialog__input").fill(title)
    teacher.get_by_role("button", name=re.compile(r"Save to Playlist", re.I)).click(force=True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Saved", re.I), timeout=20000)
    expect(_island(teacher)).to_have_class(re.compile(r"\bwb-island--ok\b"))
    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    expect(card.first.locator('[data-qa-id="playlist-card-new-tag"], .wb-tile-new')).to_be_visible(timeout=10000)
    _expect_idle_handle(teacher)


@pytest.mark.xfail(reason="Known Defect (ISLAND-04B): Save whiteboard failure retry recovery.")
@pytest.mark.class_map("scratchBoard")
def test_island_04b_save_whiteboard_failure_retry(teacher, cleanup):
    _require_action_island()
    title = f"FailWb-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: teacher.unroute("**/tce-teach-api/**/serve/custom/asset**"))
    cleanup(lambda: _set_playlist_open(teacher, True))
    failed_once = {"done": False}

    def _fail_first(route):
        if not failed_once["done"] and route.request.method == "POST":
            failed_once["done"] = True
            route.abort("failed")
        else:
            route.continue_()

    teacher.route("**/tce-teach-api/**/serve/custom/asset**", _fail_first)
    s = draw_stroke(teacher, (360, 310), (500, 360))
    cleanup(lambda: delete_path(teacher, s))
    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-whiteboard"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-whiteboard-save-playlist-btn"]').first.click(force=True)
    teacher.locator(".wb-save-dialog .wb-save-dialog__input").fill(title)
    teacher.get_by_role("button", name=re.compile(r"Save to Playlist", re.I)).click(force=True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Save failed", re.I), timeout=15000)
    expect(_island(teacher)).to_have_class(re.compile(r"\bwb-island--bad\b"))
    retry_btn = _slot(teacher).locator(".wb-island__btn").filter(has_text=re.compile(r"^Retry$", re.I))
    expect(retry_btn).to_be_visible()
    retry_btn.click(force=True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Saved", re.I), timeout=15000)


@pytest.mark.class_map("scratchBoard")
def test_island_05_worth_saving_threshold_and_hover_pause(teacher, cleanup):
    _require_action_island()
    cleanup(lambda: teacher.evaluate("() => localStorage.removeItem('wbNudgeEvery')"))
    cleanup(lambda: _set_playlist_open(teacher, True))
    teacher.evaluate("() => localStorage.setItem('wbNudgeEvery', '5')")
    s0 = draw_stroke(teacher, (340, 260), (480, 260))
    cleanup(lambda: delete_path(teacher, s0))
    expect(_island_text(teacher)).not_to_contain_text(re.compile(r"Worth saving", re.I))

    teacher.evaluate("() => localStorage.setItem('wbNudgeEvery', '1')")
    s = draw_stroke(teacher, (340, 280), (520, 340))
    cleanup(lambda: delete_path(teacher, s))
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Worth saving", re.I), timeout=15000)
    save_btn = _slot(page=teacher).locator(".wb-island__btn").filter(has_text=re.compile(r"^Save$", re.I))
    expect(save_btn).to_be_visible()
    _slot(teacher).hover()
    teacher.wait_for_timeout(1500)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Worth saving", re.I))
    save_btn.click(force=True)
    expect(teacher.locator(".wb-save-dialog")).to_be_visible(timeout=5000)
    teacher.keyboard.press("Escape")


@pytest.mark.class_map("scratchBoard")
def test_island_06_playlist_empty_nudge_and_dismiss_dot(teacher, cleanup):
    _require_action_island()
    from config.class_map import get_env_settings
    if not get_env_settings().get("supports_plan_mode", False):
        pytest.skip("Plan Mode required to create temporary empty topic")

    from pages.client_helper import switch_to_plan_mode, switch_to_teach_mode, select_topic_by_title
    topic_name = f"EmptyIsland-{int(time.time())}"
    switch_to_plan_mode(teacher)
    teacher.locator('a[title="Content Library"]').first.click(force=True)
    plan_cfg = get_env_settings()["plan"]
    ch = teacher.locator("tce-tree-menu li.chapterList").filter(has_text=re.compile(plan_cfg["chapter_pattern"], re.I)).first
    ch.click(force=True)
    tp = teacher.locator("tce-tree-menu li.topicList").filter(has_text=re.compile(plan_cfg["topic_pattern"], re.I)).first
    tp.click(force=True)
    tp.locator(".showchapterTopic .chapterButton").click(force=True)
    tp.locator("input.form-control").last.fill(topic_name)
    tp.get_by_role("button", name="Add topic", exact=True).click(force=True)
    teacher.get_by_role("button", name="Save", exact=True).click(force=True)
    expect(teacher.get_by_text("Content Saved Successfully", exact=True).filter(visible=True).first).to_be_visible(timeout=30000)

    def _cleanup_empty_topic():
        switch_to_plan_mode(teacher)
        subj_list = teacher.locator("tce-tree-menu li.subjectList").first
        if not subj_list.is_visible():
            teacher.locator('a[title="Content Library"]').first.click(force=True)
            expect(teacher.get_by_text(re.compile(r"Loading book", re.I)).first).to_be_hidden(timeout=60000)
            expect(subj_list).to_be_visible(timeout=20000)

        target_cls = teacher.get_by_text(re.compile(rf"^{re.escape(plan_cfg['grade'])}\s*\|\s*{re.escape(plan_cfg['subject'])}$")).first
        if not target_cls.is_visible():
            teacher.get_by_text(re.compile(r"Class\s+\d+\s*\|\s*.+")).filter(visible=True).first.click(force=True)
            teacher.locator(".grade-selector").filter(has_text=re.compile(rf"^{re.escape(plan_cfg['grade'])}$")).first.click(force=True)
            teacher.locator(".subject-selector").filter(has_text=re.compile(re.escape(plan_cfg["subject"]))).first.click(force=True)
            expect(teacher.locator(".grade-selector").first).to_be_hidden(timeout=10000)
            expect(teacher.get_by_text(re.compile(r"Loading book", re.I)).first).to_be_hidden(timeout=60000)

        ch_clean = teacher.locator("tce-tree-menu li.chapterList").filter(has_text=re.compile(plan_cfg["chapter_pattern"], re.I)).first
        if not ch_clean.is_visible():
            subj_node = teacher.locator("tce-tree-menu li.subjectList").filter(has_text=re.compile(plan_cfg["subject"], re.I)).first
            for _ in range(3):
                if ch_clean.is_visible():
                    break
                plus = subj_node.locator("#myplus")
                (plus if plus.is_visible() else subj_node).click(force=True)
                teacher.wait_for_timeout(400)
        tp_del = teacher.locator("tce-tree-menu li.topicList").filter(has_text=topic_name).first
        for _ in range(2):
            if tp_del.is_visible():
                break
            if ch_clean.is_visible():
                ch_clean.click(force=True)
                teacher.wait_for_timeout(400)

        if tp_del.count() == 0:
            print(f"[CLEANUP WARN] EmptyIsland topic {topic_name!r} not found for deletion", flush=True)
            return
        tp_del.hover()
        tp_del.locator("img.moreOption").first.click(force=True)
        teacher.locator(".moreOptionFlyout li.flyList").filter(has_text=re.compile(r"^\s*Delete\s*$", re.I)).first.click(force=True)
        expect(teacher.get_by_text(re.compile(r"Topic deleted successfully", re.I)).first).to_be_visible(timeout=10000)
        teacher.get_by_role("button", name="Save", exact=True).click(force=True)
        expect(teacher.get_by_text("Content Saved Successfully", exact=True).filter(visible=True).first).to_be_visible(timeout=30000)
        expect(teacher.locator("tce-tree-menu li.topicList").filter(has_text=topic_name)).to_have_count(0, timeout=10000)

    cleanup(_cleanup_empty_topic)
    switch_to_teach_mode(teacher)
    cleanup(lambda: _set_playlist_open(teacher, True))
    select_topic_by_title(teacher, topic_name)
    ensure_playlist_visible(teacher)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Playlist empty", re.I), timeout=15000)
    dismiss_btn = _slot(teacher).locator(".wb-island__close")
    expect(dismiss_btn).to_be_visible()
    dismiss_btn.click(force=True)
    _set_playlist_open(teacher, False)
    expect(_slot(teacher)).to_have_class(re.compile(r"\bwb-island-slot--dot\b"), timeout=10000)
    _set_playlist_open(teacher, True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Playlist empty", re.I), timeout=10000)


@pytest.mark.skip(reason="BLOCKED: QA teacher org has Magnet studentTest=false.")
def test_island_06b_baseline_pending_nudges():
    pass


@pytest.mark.class_map("editableScience102")
def test_island_07_resource_upload_percentage_progress(teacher, cleanup):
    _require_action_island()
    title = f"IslandUp-{int(time.time())}"
    cleanup(lambda: teacher.unroute("**/tce-teach-api/**/serve/custom/asset**"))
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    ensure_playlist_visible(teacher)

    def _delay_upload(route):
        if route.request.method == "POST":
            time.sleep(1.0)
        route.continue_()

    teacher.route("**/tce-teach-api/**/serve/custom/asset**", _delay_upload)
    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-create"]').first.click(force=True)
    form = teacher.locator("app-add-custom-asset .add-custom-asset")
    form.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
    form.locator('input[formcontrolname="title"]').first.fill(title)
    form.get_by_role("button", name="Submit").click(force=True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Adding resource|Resource added", re.I), timeout=20000)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Resource added", re.I), timeout=20000)
    expect(_island(teacher)).to_have_class(re.compile(r"\bwb-island--ok\b"))
    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    expect(card.first.locator('[data-qa-id="playlist-card-new-tag"], .wb-tile-new')).to_be_visible(timeout=10000)


@pytest.mark.class_map("editableScience102")
def test_island_08_whiteboard_card_delete_undo_and_chaining(teacher, cleanup):
    _require_action_island()
    title_a = f"IslandDelA-{int(time.time())}"
    title_b = f"IslandDelB-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title_a))
    cleanup(lambda: cleanup_owned_asset(teacher, title_b))
    _set_playlist_open(teacher, True)

    for title in (title_a, title_b):
        teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
        teacher.locator('[data-qa-id="add-resource-action-whiteboard"]').first.click(force=True)
        teacher.locator('[data-qa-id="add-resource-whiteboard-save-playlist-btn"]').first.click(force=True)
        teacher.locator(".wb-save-dialog .wb-save-dialog__input").fill(title)
        teacher.get_by_role("button", name=re.compile(r"Save to Playlist", re.I)).click(force=True)
        expect(playlist_cards(teacher).filter(has_text=title)).to_have_count(1, timeout=20000)

    card_a = playlist_cards(teacher).filter(has_text=title_a)
    card_b = playlist_cards(teacher).filter(has_text=title_b)
    card_a.first.locator(".wb-tile-more").click(force=True)
    teacher.locator('[role="menu"].wb-tile-menu .wb-tile-menu__item--delete').first.click(force=True)
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Deleted", re.I), timeout=10000)
    undo_btn = _slot(teacher).locator(".wb-island__btn").filter(has_text=re.compile(r"^Undo$", re.I))
    expect(undo_btn).to_be_visible()
    undo_btn.click(force=True)
    expect(card_a).to_have_count(1, timeout=10000)

    card_a.first.locator(".wb-tile-more").click(force=True)
    teacher.locator('[role="menu"].wb-tile-menu .wb-tile-menu__item--delete').first.click(force=True)
    card_b.first.locator(".wb-tile-more").click(force=True)
    teacher.locator('[role="menu"].wb-tile-menu .wb-tile-menu__item--delete').first.click(force=True)
    expect(card_a).to_have_count(0, timeout=15000)
    expect(card_b).to_have_count(0, timeout=15000)


@pytest.mark.skip(reason="BLOCKED: Magnet assignment sharing is outside non-Magnet Phase 1 scope.")
def test_island_09_share_whiteboard_notice():
    pass


@pytest.mark.class_map("scratchBoard")
def test_island_10_layout_no_overflow_and_refresh_reset(teacher, cleanup):
    _require_action_island()
    cleanup(lambda: teacher.emulate_media(reduced_motion="no-preference"))
    cleanup(lambda: _set_playlist_open(teacher, True))
    _set_playlist_open(teacher, False)
    s = draw_stroke(teacher, (340, 290), (500, 340))
    cleanup(lambda: delete_path(teacher, s))
    expect(_island_text(teacher)).to_contain_text(re.compile(r"Saving|Saved", re.I), timeout=15000)
    island_overflow = _island(teacher).evaluate("el => el.scrollWidth - el.clientWidth")
    assert island_overflow <= 2, f"Unexpected island horizontal overflow: {island_overflow}px"
    teacher.emulate_media(reduced_motion="reduce")
    expect(teacher.locator(".wb-fly-ghost")).to_have_count(0)
    teacher.reload(wait_until="domcontentloaded")
    _expect_idle_handle(teacher)
    expect(teacher.locator('[data-qa-id="playlist-card-new-tag"], .wb-tile-new')).to_have_count(0)
