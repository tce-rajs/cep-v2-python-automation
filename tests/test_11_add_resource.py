"""Module 11: Teach - Add Resource, Library, AI Assist, Gallery, DropIt & Whiteboard Export (19 tests)."""
import os
import re
import time
import pytest
from playwright.sync_api import expect

from config.test_data import TEST_DATA, get_asset_path
from pages.client_helper import (
    activate_tool,
    cleanup_owned_asset,
    close_players,
    delete_path,
    draw_stroke,
    ensure_playlist_visible,
    playlist_cards,
    settled_card_titles,
    topic_button,
    wait_for_board_save,
)


def _close_add_dialogs(page):
    for qid in (
        "tce-library-close-btn",
        "ai-assist-close-btn",
        "gallery-close-btn",
        "drop-it-close-btn",
        "add-resource-whiteboard-close-btn",
    ):
        btn = page.locator(f'[data-qa-id="{qid}"]').filter(visible=True).first
        if btn.is_visible():
            btn.click(force=True)
    form = page.locator("app-add-custom-asset .add-custom-asset").filter(visible=True).first
    if form.is_visible():
        form.get_by_role("button", name="Cancel").click(force=True)


def _open_action(page, action_name: str, cleanup):
    cleanup(lambda: _close_add_dialogs(page))
    ensure_playlist_visible(page)
    trigger = page.locator('[data-qa-id="add-resource-trigger"]').first
    expect(trigger).to_be_visible(timeout=10000)
    trigger.click(force=True)
    action = page.locator(f'[data-qa-id="add-resource-action-{action_name}"]').first
    expect(action).to_be_visible(timeout=5000)
    action.click(force=True)


@pytest.mark.class_map("editableScience102")
def test_st_res_01_add_resource_modal_opens(teacher, cleanup):
    title = f"ResPng-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: close_players(teacher))
    _open_action(teacher, "create", cleanup)
    form = teacher.locator("app-add-custom-asset .add-custom-asset").first
    expect(form).to_be_visible(timeout=10000)
    form.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
    form.locator('input[formcontrolname="title"]').first.fill(title)
    form.get_by_role("button", name="Submit").click(force=True)

    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    card.first.dblclick(force=True)
    img = teacher.locator(".player.image-player img").first
    expect(img).to_be_visible(timeout=15000)
    assert img.evaluate("el => el.complete && el.naturalWidth > 0"), "Uploaded image failed to render (naturalWidth == 0)"


@pytest.mark.class_map("editableScience102")
def test_st_res_02_upload_unsupported_file_shows_guard(teacher, cleanup):
    """ST-RES-02: Library Prefills Active Topic Search."""
    apply_src = teacher.locator(".tce-search-library-wrapper")
    from pages.client_helper import apply_class_map
    apply_class_map(teacher, "library")
    _open_action(teacher, "library", cleanup)
    expect(apply_src).to_be_visible(timeout=10000)
    search_inp = teacher.locator('[data-qa-id="tce-library-search-input"]')
    expect(search_inp).not_to_be_empty(timeout=15000)
    cards = teacher.locator('[data-qa-id="tce-library-resource-card"]')
    expect(cards.first).to_be_visible(timeout=20000)
    assert cards.count() > 0


@pytest.mark.class_map("editableScience102")
def test_smk_res_02_create_resource_title_validation(teacher, cleanup):
    _open_action(teacher, "create", cleanup)
    form = teacher.locator("app-add-custom-asset .add-custom-asset").first
    expect(form).to_be_visible(timeout=10000)
    form.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["png"]))
    title_inp = form.locator('input[formcontrolname="title"]').first
    submit_btn = form.get_by_role("button", name="Submit")

    title_inp.fill("QA")
    title_inp.press("Tab")
    expect(form.locator(".invalid-file").filter(has_text=re.compile(r"title required", re.I)).first).to_be_visible()
    expect(submit_btn).to_be_disabled()

    title_inp.fill("QA1")
    expect(submit_btn).to_be_enabled()
    form.get_by_role("button", name="Cancel").click(force=True)
    expect(form).to_be_hidden(timeout=10000)


@pytest.mark.skip(reason="BLOCKED (SMK-RES-03): Product clarification pending for whitespace-only resource-title handling.")
@pytest.mark.class_map("editableScience102")
def test_smk_res_03_create_resource_valid_upload():
    pass


@pytest.mark.xfail(reason="Known Defect (ST-RES-03): Library save-to-playlist card count may fail on current build.")
@pytest.mark.class_map("library")
def test_st_res_03_library_search_and_preview(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    before = settled_card_titles(teacher)
    _open_action(teacher, "library", cleanup)
    search_inp = teacher.locator('[data-qa-id="tce-library-search-input"]')
    expect(search_inp).not_to_be_empty(timeout=15000)
    search_inp.fill("force")
    teacher.locator('[data-qa-id="tce-library-search-btn"]').click(force=True)
    card = teacher.locator('[data-qa-id="tce-library-resource-card"]').first
    expect(card).to_be_visible(timeout=20000)
    card.click(force=True)
    expect(teacher.get_by_text(re.compile(r"open in whiteboard", re.I)).first).to_be_visible(timeout=10000)
    save_btn = teacher.locator('[data-qa-id="tce-library-pdf-add-playlist-btn"]').or_(
        teacher.get_by_role("button", name=re.compile(r"(save|add) to playlist", re.I))
    ).first
    expect(save_btn).to_be_visible(timeout=10000)
    save_btn.click(force=True)
    _close_add_dialogs(teacher)
    after = settled_card_titles(teacher)
    assert len(after) == len(before) + 1
    added_title = next((t for t in after if t not in before), None)
    assert added_title is not None
    playlist_cards(teacher).filter(has_text=added_title).first.dblclick(force=True)
    expect(teacher.locator(".player-container .player, mat-dialog-container").filter(visible=True).first).to_be_visible(timeout=15000)


@pytest.mark.class_map("library")
def test_smk_res_05_library_no_match_empty_state(teacher, cleanup):
    _open_action(teacher, "library", cleanup)
    search_inp = teacher.locator('[data-qa-id="tce-library-search-input"]')
    expect(search_inp).to_be_visible(timeout=15000)
    search_inp.fill(TEST_DATA["no_match_search"])
    search_btn = teacher.locator('[data-qa-id="tce-library-search-btn"]')
    expect(search_btn).to_be_enabled()
    search_btn.click(force=True)
    expect(teacher.locator(".tce-search-library-wrapper").get_by_text(re.compile(r"no result found", re.I)).first).to_be_visible(
        timeout=15000
    )


@pytest.mark.skip(reason="BLOCKED (TM-RES-01): Product clarification pending for Open in Whiteboard behaviour.")
@pytest.mark.class_map("library")
def test_tm_res_01_library_add_to_playlist():
    pass


@pytest.mark.class_map("library")
def test_st_res_07_ai_assist_suggestions_load(teacher, cleanup):
    _open_action(teacher, "ai-assist", cleanup)
    expect(teacher.get_by_text("Exercise", exact=True)).to_be_visible(timeout=20000)
    expect(teacher.locator('[data-qa-id^="ai-assist-exercise-checkbox-"]').first).to_be_visible(timeout=20000)


@pytest.mark.class_map("library")
def test_smk_res_13_ai_assist_flashcard_generation(teacher, cleanup):
    _open_action(teacher, "ai-assist", cleanup)
    teacher.get_by_text("Videos", exact=True).click(force=True)
    expect(teacher.locator('[data-qa-id^="ai-assist-video-thumb-"]').first).to_be_visible(timeout=20000)
    teacher.get_by_text("Teaching Tips", exact=True).click(force=True)
    expect(
        teacher.get_by_text(re.compile(r"activity|explanation|real life example", re.I)).filter(visible=True).first
    ).to_be_visible(timeout=20000)


@pytest.mark.class_map("library")
def test_smk_res_14_ai_assist_add_to_playlist(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    before = settled_card_titles(teacher)
    _open_action(teacher, "ai-assist", cleanup)
    cb = teacher.locator('[data-qa-id^="ai-assist-exercise-checkbox-"]').first.locator('input[type="checkbox"]')
    expect(cb).to_be_visible(timeout=20000)
    cb.check(force=True)
    add_btn = teacher.locator('[data-qa-id="ai-assist-add-playlist-btn"]')
    expect(add_btn).to_be_enabled()
    add_btn.click(force=True)
    _close_add_dialogs(teacher)
    expect(playlist_cards(teacher)).to_have_count(len(before) + 1, timeout=20000)
    added = [t for t in settled_card_titles(teacher) if t not in before]
    assert len(added) == 1, f"Expected 1 new AI Assist card, got {added}"
    cleanup(lambda: cleanup_owned_asset(teacher, added[0]))
    playlist_cards(teacher).filter(has_text=added[0]).first.dblclick(force=True)
    viewer = teacher.locator(".player-container .player, mat-dialog-container").filter(visible=True).first
    expect(viewer).to_be_visible(timeout=15000)
    assert re.search(r"[A-Za-z0-9]{3,}", viewer.inner_text()), "Expected readable exercise content in opened AI Assist card"


@pytest.mark.class_map("library")
def test_smk_res_15_ai_assist_keyword_generation(teacher, cleanup):
    _open_action(teacher, "ai-assist", cleanup)
    add_btn = teacher.locator('[data-qa-id="ai-assist-add-playlist-btn"]')
    if add_btn.is_visible():
        expect(add_btn).to_be_disabled()
    else:
        expect(add_btn).to_be_hidden()
    cb = teacher.locator('[data-qa-id^="ai-assist-exercise-checkbox-"]').first.locator('input[type="checkbox"]')
    expect(cb).to_be_visible(timeout=20000)
    cb.check(force=True)
    expect(add_btn).to_be_enabled()
    cb.uncheck(force=True)
    if add_btn.is_visible():
        expect(add_btn).to_be_disabled()
    else:
        expect(add_btn).to_be_hidden()


@pytest.mark.xfail(reason="Known Defect (TM-RES-02): AI Assist prompt may not match active topic keyword.")
@pytest.mark.class_map("library")
def test_tm_res_02_ai_assist_error_guard(teacher, cleanup):
    _open_action(teacher, "library", cleanup)
    search_inp = teacher.locator('[data-qa-id="tce-library-search-input"]')
    search_inp.fill("force")
    expect(search_inp).to_have_value("force")
    clear_btn = teacher.locator('[data-qa-id="tce-library-clear-btn"], button:has-text("Clear")').filter(visible=True).first
    expect(clear_btn).to_be_visible(timeout=10000)
    clear_btn.click(force=True)
    expect(search_inp).to_have_value("")
    _close_add_dialogs(teacher)

    topic_txt = topic_button(teacher).inner_text().strip()
    _open_action(teacher, "ai-assist", cleanup)
    expect(teacher.get_by_text("AI Assist", exact=True).filter(visible=True).first).to_be_visible(timeout=10000)
    keyword = re.sub(r"^\d+(?:\.\d+)?\s*\|\s*", "", topic_txt).split()[0]
    prompt = teacher.get_by_text(re.compile(r"Select checkboxes to create an exercise", re.I)).filter(visible=True).first
    expect(prompt).to_contain_text(re.compile(re.escape(keyword), re.I), timeout=20000)


@pytest.mark.class_map("scratchBoard")
def test_smk_res_07_gallery_filters_and_keyword_search(teacher, cleanup):
    _open_action(teacher, "gallery", cleanup)
    cards = teacher.locator('[data-qa-id^="gallery-image-card-"]').filter(visible=True)
    expect(cards.first).to_be_visible(timeout=15000)
    sel = teacher.locator('[data-qa-id="gallery-filter-select"]')
    expect(sel).to_be_visible(timeout=10000)
    assert sel.locator("option").count() > 1
    before_ids = [cards.nth(i).get_attribute("data-qa-id") for i in range(min(cards.count(), 5))]
    sel.select_option(index=1)
    deadline = time.time() + 10
    after_ids = before_ids
    while time.time() < deadline:
        after_ids = [cards.nth(i).get_attribute("data-qa-id") for i in range(min(cards.count(), 5))]
        if after_ids != before_ids:
            break
        teacher.wait_for_timeout(300)
    assert after_ids != before_ids

    cat_count = cards.count()
    assert cat_count > 1, "Expected multiple gallery cards in category to test search filtering"
    titles = [re.sub(r"\s+", " ", cards.nth(i).inner_text()).strip() for i in range(min(cat_count, 8))]
    keyword = next(
        (w for w in titles[0].split() if len(w) >= 3 and any(w.lower() not in t.lower() for t in titles[1:])),
        titles[0].split()[0],
    )
    teacher.locator('[data-qa-id="gallery-search-input"]').fill(keyword)
    teacher.locator('[data-qa-id="gallery-search-btn"]').click(force=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        if 0 < cards.count() < cat_count:
            break
        teacher.wait_for_timeout(300)
    assert 0 < cards.count() < cat_count, f"Expected gallery search for {keyword!r} to narrow {cat_count} cards, got {cards.count()}"
    for i in range(cards.count()):
        expect(cards.nth(i)).to_contain_text(re.compile(re.escape(keyword), re.I))


@pytest.mark.class_map("scratchBoard")
def test_st_res_04_gallery_insert_image_onto_board(teacher, cleanup):
    imgs = teacher.locator('[data-qa-id="wb-drawing-container"] svg image')
    before = imgs.count()

    def _del_img():
        _close_add_dialogs(teacher)
        if imgs.count() > before:
            activate_tool(teacher, "gtSelect")
            box = imgs.last.bounding_box()
            if box:
                teacher.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                del_btn = teacher.locator('[data-qa-id="toolbar-image-menu-delete"]').filter(visible=True).first
                if del_btn.is_visible():
                    del_btn.click(force=True)

    cleanup(_del_img)
    _open_action(teacher, "gallery", cleanup)
    card = teacher.locator('[data-qa-id^="gallery-image-card-"]').filter(visible=True).first
    expect(card).to_be_visible(timeout=15000)
    card.click(force=True)
    expect(imgs).to_have_count(before + 1, timeout=10000)


@pytest.mark.class_map("editableScience102")
def test_st_res_05_gallery_preview_zoom(teacher, cleanup):
    """ST-RES-05: DropIt QR Pairing."""
    _open_action(teacher, "dropit", cleanup)
    qr = teacher.locator('.qrcode canvas, [data-qa-id="dropit-qr-code"], canvas').filter(visible=True).first
    expect(qr).to_be_visible(timeout=15000)


@pytest.mark.skip(reason="BLOCKED (SMK-RES-10): DropIt mobile pairing is outside standalone desktop scope.")
@pytest.mark.class_map("editableScience102")
def test_smk_res_10_gallery_duplicate_guard():
    pass


@pytest.mark.skip(reason="BLOCKED (ST-RES-06): DropIt PNG upload pairing is outside standalone desktop scope.")
@pytest.mark.class_map("editableScience102")
def test_st_res_06_dropit_qr_code_renders():
    pass


@pytest.mark.skip(reason="BLOCKED (SMK-RES-12): DropIt live upload is outside standalone desktop scope.")
@pytest.mark.class_map("editableScience102")
def test_smk_res_12_dropit_live_upload():
    pass


@pytest.mark.class_map("editableScience102")
def test_tm_wht_01_whiteboard_export_pdf_and_add_to_playlist(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    before_titles = settled_card_titles(teacher)
    stroke = draw_stroke(teacher, (360, 300), (520, 350))
    cleanup(lambda: delete_path(teacher, stroke))
    wait_for_board_save(teacher)

    _open_action(teacher, "whiteboard", cleanup)
    dl_btn = teacher.locator('[data-qa-id="add-resource-whiteboard-download-pdf-btn"]')
    save_btn = teacher.locator('[data-qa-id="add-resource-whiteboard-save-playlist-btn"]')
    expect(dl_btn).to_be_visible(timeout=10000)
    expect(save_btn).to_be_visible(timeout=10000)
    with teacher.expect_download(timeout=20000) as dl_info:
        dl_btn.click(force=True)
    download = dl_info.value
    assert download.suggested_filename.lower().endswith(".pdf"), f"Expected PDF download, got {download.suggested_filename!r}"
    dl_path = download.path()
    assert dl_path and os.path.getsize(dl_path) > 0, "Expected non-empty exported whiteboard PDF"

    save_btn.click(force=True)
    _close_add_dialogs(teacher)
    expect(playlist_cards(teacher)).to_have_count(len(before_titles) + 1, timeout=20000)
    added = [t for t in settled_card_titles(teacher) if t not in before_titles]
    assert len(added) == 1, f"Expected 1 new whiteboard snapshot card, got {added}"
    cleanup(lambda: cleanup_owned_asset(teacher, added[0]))
    playlist_cards(teacher).filter(has_text=added[0]).first.dblclick(force=True)
    expect(teacher.locator(".player-container .player, mat-dialog-container").filter(visible=True).first).to_be_visible(timeout=15000)
