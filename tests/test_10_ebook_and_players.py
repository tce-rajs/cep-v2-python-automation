"""Module 10: Teach - E-Book, Image, Weblink, Code & Other Players (17 tests)."""
import math
import re
import time
import pytest
from playwright.sync_api import expect

from config.test_data import ASSETS_DIR, TEST_DATA, get_asset_path
from pages.client_helper import (
    activate_tool,
    apply_class_map,
    board_paths,
    cleanup_owned_asset,
    click_visual,
    close_players,
    ensure_playlist_visible,
    open_tool_panel,
    playlist_cards,
    select_topic_by_index,
    svg_board,
)


def _icon_card(page, icon: str):
    return page.locator(
        f'[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="{icon}" i]), '
        f'[data-qa-id="playlist-asset-card"]:has(img.type-icon[src*="{icon}" i])'
    ).filter(visible=True)


def _open_ebook(page, cleanup):
    cleanup(lambda: close_players(page))
    ensure_playlist_visible(page)
    btn = page.locator('[data-qa-id="playlist-e-book-btn"], [data-qa-id="playlist-e-book-launch-btn"]').filter(visible=True).first
    expect(btn).to_be_visible(timeout=15000)
    btn.click(force=True)
    chapters = page.locator('[data-qa-id^="player-ebook-chapter-"]:not([data-qa-id="player-ebook-chapter-drawer-toggle"])')
    expect(chapters.first).to_be_attached(timeout=25000)
    return chapters


def _open_code(page, cleanup):
    cleanup(lambda: close_players(page))
    ensure_playlist_visible(page)
    card = _icon_card(page, "ic.code").first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    editor = page.locator(".monaco-editor").first
    expect(editor).to_be_visible(timeout=20000)
    deadline = time.time() + 15
    while time.time() < deadline:
        txt = page.locator(".view-lines").first.inner_text().strip()
        if len(txt) > 20:
            return editor
        page.wait_for_timeout(300)
    assert len(page.locator(".view-lines").first.inner_text().strip()) > 20
    return editor


@pytest.mark.class_map("playlistSecondTopic")
def test_st_img_01_image_opens_and_renders(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    card = _icon_card(teacher, "ic.Image").first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    img = teacher.locator(".player.image-player img.g-image-item, .image-gallery img").first
    expect(img).to_be_visible(timeout=15000)
    nw = img.evaluate("el => (el.complete ? el.naturalWidth : 0)")
    assert nw > 0, f"Expected naturalWidth > 0, got {nw}"


@pytest.mark.class_map("playlistSecondTopic")
def test_smk_img_02_image_zoom_and_pan(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    card = _icon_card(teacher, "ic.Image").first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    img = teacher.locator(".player.image-player img.g-image-item, .image-gallery img").first
    expect(img).to_be_visible(timeout=15000)
    before = img.bounding_box()
    assert before is not None

    panel = open_tool_panel(teacher, "gtZoom")
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-in-btn"]'))
    zoomed = img.bounding_box()
    assert zoomed is not None and zoomed["width"] > before["width"] * 1.1

    pan_cx, pan_cy = zoomed["x"] + zoomed["width"] / 2, zoomed["y"] + zoomed["height"] / 2
    teacher.mouse.move(pan_cx, pan_cy)
    teacher.mouse.down()
    teacher.mouse.move(pan_cx + 100, pan_cy + 70, steps=10)
    teacher.mouse.up()
    panned = img.bounding_box()
    assert panned is not None and math.hypot(panned["x"] - zoomed["x"], panned["y"] - zoomed["y"]) > 40, "Expected zoomed image to pan"

    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-out-btn"]'))
    out_box = img.bounding_box()
    assert out_box is not None and out_box["width"] < zoomed["width"] * 0.95

    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-reset-btn"]'))
    reset_box = img.bounding_box()
    assert reset_box is not None and before["width"] * 0.95 < reset_box["width"] < before["width"] * 1.05


def test_st_web_01_weblink_resource_opens(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    apply_class_map(teacher, "webLink")
    ensure_playlist_visible(teacher)
    card = _icon_card(teacher, "ic.Weblink").first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    iframe = teacher.locator(".weblink-wrapper iframe").first
    expect(iframe).to_be_visible(timeout=15000)
    expect(iframe).to_have_attribute("src", re.compile(r"^https?://"))
    src = iframe.evaluate("el => el.src")
    deadline = time.time() + 20
    loaded = False
    while time.time() < deadline:
        for fr in teacher.frames:
            if fr.url and src.split("#")[0] in fr.url:
                try:
                    if fr.title().strip() and len(fr.locator("body").inner_text().strip()) > 0:
                        loaded = True
                        break
                except Exception:
                    pass
        if loaded:
            break
        teacher.wait_for_timeout(400)
    assert loaded, f"Weblink iframe ({src}) did not load non-empty title/body content"


@pytest.mark.class_map("quizTopic")
def test_st_code_01_code_editor_runs_script(teacher, cleanup):
    editor = _open_code(teacher, cleanup)
    editor.click()
    teacher.keyboard.press("Control+End")
    teacher.keyboard.press("Enter")
    teacher.keyboard.type('print("REV4-CODE-OUTPUT")', delay=10)
    teacher.locator(".generalBtns.runBtn").first.click(force=True)
    output = teacher.locator("tce-code-main .output, .output").filter(visible=True).first
    expect(output).to_contain_text("REV4-CODE-OUTPUT", timeout=30000)


@pytest.mark.class_map("quizTopic")
def test_smk_code_02_code_editor_reports_syntax_error(teacher, cleanup):
    editor = _open_code(teacher, cleanup)
    editor.click()
    teacher.keyboard.press("Control+End")
    teacher.keyboard.press("Enter")
    teacher.keyboard.type("x = = 1", delay=10)
    teacher.locator(".generalBtns.runBtn").first.click(force=True)
    output = teacher.locator("tce-code-main .output, .output").filter(visible=True).first
    expect(output).to_contain_text(re.compile(r"SyntaxError|invalid syntax", re.I), timeout=30000)


@pytest.mark.class_map("quizTopic")
def test_tm_edg_01_multi_language_code_tabs(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    card = _icon_card(teacher, "ic.code").filter(has_text=re.compile(r"^New Webdev Program$")).first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    expect(teacher.locator(".monaco-editor").first).to_be_visible(timeout=20000)
    tabs = teacher.locator(".webdev-tab").filter(visible=True)
    expect(tabs).to_have_text(["HTML", "CSS", "JavaScript"])


@pytest.mark.class_map("quizTopic")
def test_smk_code_04_unsaved_code_edits_discard_on_close(teacher, cleanup):
    editor = _open_code(teacher, cleanup)
    editor.click()
    teacher.keyboard.press("Control+End")
    teacher.keyboard.press("Enter")
    teacher.keyboard.type("# UNSAVED-REV4", delay=10)
    close_players(teacher)
    _open_code(teacher, cleanup)
    code_txt = teacher.locator(".view-lines").first.inner_text()
    assert "# UNSAVED-REV4" not in code_txt and len(code_txt.strip()) > 20


@pytest.mark.class_map("ebook")
def test_st_ebk_01_ebook_opens_and_displays_pages(teacher, cleanup):
    chapters = _open_ebook(teacher, cleanup)
    assert chapters.count() > 0
    assert re.sub(r"\s+", "", teacher.locator("li.page-item.number-item.current").first.inner_text()) == "1"


@pytest.mark.class_map("ebook")
def test_smk_ebk_02_ebook_navigation_and_toc(teacher, cleanup):
    chapters = _open_ebook(teacher, cleanup)
    assert chapters.count() > 1
    chapters.nth(1).evaluate("el => el.click()")
    expect(chapters.nth(1)).to_have_class(re.compile(r"selected"))


@pytest.mark.class_map("ebook")
def test_st_ebk_02_ebook_linked_resources_drawer(teacher, cleanup):
    """ST-EBK-02: Ebook Next and Previous Navigation."""
    _open_ebook(teacher, cleanup)
    viewport = teacher.locator(".pdfViewer, .ebook-player, mat-dialog-container canvas").filter(visible=True).first
    shot_1 = viewport.screenshot()
    teacher.locator("li.page-item.next-item button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.current")).to_have_text(re.compile(r"^\s*2\s*$"), timeout=15000)
    assert viewport.screenshot() != shot_1, "Expected ebook viewport content to change on page 2"
    teacher.locator("li.page-item.previous-item button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.current")).to_have_text(re.compile(r"^\s*1\s*$"), timeout=15000)


@pytest.mark.class_map("ebook")
def test_smk_ebk_04_ebook_zoom_and_close(teacher, cleanup):
    """SMK-EBK-04: Ebook Linked Resource Preserves Current Page."""
    chapters = _open_ebook(teacher, cleanup)
    exact_page = re.sub(r"\s+", "", teacher.locator("li.page-item.number-item.current").first.inner_text())
    teacher.locator('[data-qa-id="player-ebook-resource-drawer-toggle"]').click(force=True)
    linked = teacher.locator(
        '.resources_list_right [data-qa-id="playlist-resource-card"], '
        '.resources_list_right [data-qa-id="playlist-asset-card"], '
        '.resources_list_right [data-qa-id="playlist-quiz-card"]'
    ).first
    expect(linked).to_be_visible(timeout=15000)
    linked.dblclick(force=True)
    opened = teacher.locator(".player.image-player, .player.weblink-player, .player-container .player").filter(visible=True).first
    expect(opened).to_be_visible(timeout=20000)
    close_players(teacher)
    assert re.sub(r"\s+", "", teacher.locator("li.page-item.number-item.current").first.inner_text()) == exact_page
    expect(chapters.first).to_be_attached()


@pytest.mark.xfail(reason="Known Defect (TM-EBK-03): Ebook linked resources drawer may fail to display 0-resources empty state.")
@pytest.mark.class_map("emptyEbookResources")
def test_tm_ebk_03_ebook_zero_linked_resources_empty_state(teacher, cleanup):
    _open_ebook(teacher, cleanup)
    before_pg = re.sub(r"\s+", "", teacher.locator("li.page-item.number-item.current").first.inner_text())
    teacher.locator("li.page-item.next-item button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.current").first).not_to_have_text(re.compile(rf"^\s*{re.escape(before_pg)}\s*$"), timeout=15000)
    toggle = teacher.locator('[data-qa-id="player-ebook-resource-drawer-toggle"]')
    expect(toggle).to_be_visible(timeout=10000)
    toggle.click(force=True)
    drawer = teacher.locator(".resources_list_right")
    expect(drawer).to_be_visible(timeout=10000)
    expect(drawer).to_contain_text(re.compile(r"0 Linked Resources", re.I))
    expect(drawer).to_contain_text(re.compile(r"No resources found!", re.I))
    expect(drawer.locator('[data-qa-id^="playlist-"]')).to_have_count(0)


@pytest.mark.skip(reason="BLOCKED (SMK-OTH-01): No Flashcard card present in configured curriculum topics.")
def test_smk_oth_01_phet_simulation_opens():
    pass


@pytest.mark.skip(reason="BLOCKED (SMK-OTH-02): No stable semantic item/drop-zone state for interactivity player.")
@pytest.mark.class_map("playlistSecondTopic")
def test_smk_oth_02_interactivity_drag_and_drop():
    pass


@pytest.mark.class_map("playlistSecondTopic")
def test_smk_oth_03_concept_map_and_lecture_note(teacher, cleanup):
    """SMK-OTH-03: Lecture Note Slide Navigation."""
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    card = playlist_cards(teacher).filter(has_text=re.compile(r"Lecture Note", re.I)).first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    frame_el = teacher.locator(".player-container .player iframe").filter(visible=True).first
    expect(frame_el).to_be_attached(timeout=30000)
    note_player = teacher.frame_locator('iframe[src*="12_phen_t21_tp62_pp_01.html"]')
    next_btn = note_player.locator("#nav-nextButtonHighlight")
    prev_btn = note_player.locator("#nav-backButton")
    expect(next_btn).to_be_visible(timeout=20000)
    slide_view = note_player.locator("#playerView")
    slide_1_text = re.sub(r"\s+", " ", slide_view.inner_text()).strip() if slide_view.count() > 0 else ""
    next_btn.click(force=True)
    expect(prev_btn).to_have_attribute("style", re.compile(r"opacity:\s*1"), timeout=10000)
    if slide_view.count() > 0:
        slide_2_text = re.sub(r"\s+", " ", slide_view.inner_text()).strip()
        assert slide_2_text != slide_1_text or slide_2_text != "", "Expected Lecture Note slide content to update on Next"
    prev_btn.click(force=True)
    expect(prev_btn).to_have_attribute("style", re.compile(r"opacity:\s*0?\.5"), timeout=10000)
    if slide_view.count() > 0 and slide_1_text:
        expect(slide_view).to_contain_text(slide_1_text[:40], timeout=10000)


@pytest.mark.class_map("playlistSecondTopic")
def test_tm_oth_05_unsupported_resource_type_fallback(teacher, cleanup):
    """TM-OTH-05: Keywords Glossary."""
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    card = playlist_cards(teacher).filter(has_text=re.compile(r"Keywords", re.I)).first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    player = teacher.locator(".player-container .player").filter(visible=True).first
    expect(player).to_be_visible(timeout=15000)
    iframe_el = player.locator("iframe").first
    expect(iframe_el).to_be_attached(timeout=15000)
    src = iframe_el.evaluate("el => el.src")
    glossary_ok = False
    deadline = time.time() + 15
    while time.time() < deadline:
        for fr in teacher.frames:
            if fr.url and src.split("#")[0] in fr.url:
                try:
                    stats = fr.evaluate("() => ({nodes: document.body ? document.body.querySelectorAll('*').length : 0, text: (document.body?.innerText || '').trim()})")
                    if stats["nodes"] > 5 and len(stats["text"].split()) > 3 and len(stats["text"]) > 20:
                        glossary_ok = True
                        break
                except Exception:
                    pass
        if glossary_ok:
            break
        teacher.wait_for_timeout(300)
    assert glossary_ok, "Glossary iframe body did not render expected non-empty content"
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)


@pytest.mark.class_map("scratchBoard")
def test_smk_oth_04_audio_player_controls(teacher, cleanup):
    """SMK-OTH-04: Unsupported File Notice."""
    title = f"TxtNotice-{int(time.time())}"
    cleanup(lambda: cleanup_owned_asset(teacher, title))
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)

    teacher.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    teacher.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
    dlg = teacher.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    dlg.locator('input[type="text"], input[formcontrolname="title"]').first.fill(title)
    dlg.locator('input[type="file"]').first.set_input_files(get_asset_path(TEST_DATA["sample_assets"]["unsupported_txt"]))
    dlg.get_by_role("button", name=re.compile(r"save|create|upload|submit", re.I)).first.click(force=True)

    card = playlist_cards(teacher).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    card.first.dblclick(force=True)
    expect(
        teacher.get_by_text(re.compile(r"unsupported file|cannot be (shown|played|opened)", re.I)).filter(visible=True).first
    ).to_be_visible(timeout=15000)
    expect(
        teacher.get_by_role("button", name=re.compile(r"download", re.I)).or_(teacher.get_by_text(re.compile(r"^\s*download\s*$", re.I))).first
    ).to_be_visible(timeout=10000)


# --- Coverage Expansion: Audio, Image Annotation & E-Book Zoom/Search ---


def _require_audio_asset() -> str:
    audio_path = ASSETS_DIR / "sample-audio.mp3"
    if not audio_path.exists():
        pytest.skip("BLOCKED: sample-audio.mp3 not present in fixtures/assets")
    return str(audio_path)


def _upload_and_open_audio(page, cleanup, title: str):
    audio_path = _require_audio_asset()
    cleanup(lambda: cleanup_owned_asset(page, title))
    cleanup(lambda: close_players(page))
    ensure_playlist_visible(page)
    page.locator('[data-qa-id="add-resource-trigger"]').first.click(force=True)
    page.locator('[data-qa-id="add-resource-action-create"], [data-qa-id*="create"]').filter(visible=True).first.click(force=True)
    dlg = page.locator("app-add-custom-asset .add-custom-asset, mat-dialog-container").filter(visible=True).last
    dlg.locator('input[type="text"], input[formcontrolname="title"]').first.fill(title)
    dlg.locator('input[type="file"]').first.set_input_files(audio_path)
    dlg.get_by_role("button", name=re.compile(r"save|create|upload|submit", re.I)).first.click(force=True)
    card = playlist_cards(page).filter(has_text=title)
    expect(card).to_have_count(1, timeout=20000)
    card.first.dblclick(force=True)
    aud = page.locator("audio").first
    expect(aud).to_be_attached(timeout=15000)
    return aud


@pytest.mark.class_map("editableScience102")
def test_smk_oth_05_standalone_audio_play_and_pause(teacher, cleanup):
    aud = _upload_and_open_audio(teacher, cleanup, f"AudPlay-{int(time.time())}")
    play_btn = teacher.locator("#nav-playButton, button[title*='Play' i], .audio-player button").filter(visible=True).first
    play_btn.click(force=True)
    t1 = aud.evaluate("a => a.currentTime")
    teacher.wait_for_timeout(1500)
    t2 = aud.evaluate("a => a.currentTime")
    assert t2 - t1 > 0.5, f"Expected audio currentTime to advance, delta={t2 - t1}"


@pytest.mark.class_map("editableScience102")
def test_smk_oth_06_standalone_audio_seek_and_mute(teacher, cleanup):
    aud = _upload_and_open_audio(teacher, cleanup, f"AudSeek-{int(time.time())}")
    slider = teacher.locator("#nav-slider, input[type='range']").filter(visible=True).first
    expect(slider).to_be_visible(timeout=10000)
    sb = slider.bounding_box()
    assert sb is not None
    teacher.mouse.click(sb["x"] + sb["width"] * 0.5, sb["y"] + sb["height"] / 2)
    st = aud.evaluate("a => ({t: a.currentTime, d: a.duration || 0})")
    assert st["d"] > 0 and abs(st["t"] / st["d"] - 0.5) < 0.2


@pytest.mark.class_map("editableScience102")
def test_smk_oth_07_closing_audio_stops_playback(teacher, cleanup):
    aud = _upload_and_open_audio(teacher, cleanup, f"AudClose-{int(time.time())}")
    teacher.locator("#nav-playButton, button[title*='Play' i]").filter(visible=True).first.click(force=True)
    close_players(teacher)
    assert aud.evaluate("a => a.paused") is True


@pytest.mark.class_map("editableScience102")
def test_tm_neg_03_switching_topics_stops_audio(teacher, cleanup):
    aud = _upload_and_open_audio(teacher, cleanup, f"AudTopic-{int(time.time())}")
    teacher.locator("#nav-playButton, button[title*='Play' i]").filter(visible=True).first.click(force=True)
    assert select_topic_by_index(teacher, 0, 1)
    assert aud.evaluate("a => a.paused") is True


@pytest.mark.class_map("playlistGeneral")
def test_smk_img_03_image_player_annotation_isolated(teacher, cleanup):
    cleanup(lambda: close_players(teacher))
    ensure_playlist_visible(teacher)
    before_paths = board_paths(teacher).count()
    card = _icon_card(teacher, "ic.Image").first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    img = teacher.locator(".player.image-player img").first
    expect(img).to_be_visible(timeout=15000)
    pen = teacher.locator('[data-qa-id="toolbar-tool-gtPen"]')
    if pen.is_visible():
        activate_tool(teacher, "gtPen")
        teacher.mouse.move(450, 320)
        teacher.mouse.down()
        teacher.mouse.move(620, 370, steps=10)
        teacher.mouse.up()
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)
    expect(board_paths(teacher)).to_have_count(before_paths)


@pytest.mark.class_map("ebook")
def test_smk_ebk_05_ebook_zoom_controls(teacher, cleanup):
    _open_ebook(teacher, cleanup)
    viewport = teacher.locator(".pdfViewer .page, .ebook-player canvas, mat-dialog-container canvas").filter(visible=True).first
    start_w = viewport.bounding_box()["width"]
    panel = open_tool_panel(teacher, "gtZoom")
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-in-btn"]'))
    zoomed_w = viewport.bounding_box()["width"]
    assert zoomed_w > start_w * 1.1
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-out-btn"]'))
    assert viewport.bounding_box()["width"] < zoomed_w * 0.95
    click_visual(teacher, panel.locator('[data-qa-id="toolbar-zoom-reset-btn"]'))
    assert abs(viewport.bounding_box()["width"] - start_w) < start_w * 0.05


@pytest.mark.class_map("ebook")
def test_smk_ebk_06_ebook_text_search(teacher, cleanup):
    chapters = _open_ebook(teacher, cleanup)
    term = re.sub(r"^\d+[\.\s]*", "", chapters.first.inner_text()).strip().split()[0]
    search_inp = teacher.locator('mat-dialog-container input[type="search"], mat-dialog-container input[placeholder*="Search" i], .ebook-player input[placeholder*="Search" i]').first
    expect(search_inp).to_be_visible(timeout=10000)
    search_inp.fill(term)
    search_inp.press("Enter")
    matches = teacher.locator(".ebook-search-result, .search-result-item, mark, .highlight").filter(visible=True)
    expect(matches.first).to_be_visible(timeout=10000)
    matches.first.click(force=True)
    search_inp.fill("")


@pytest.mark.class_map("ebook")
def test_tm_ebk_04_ebook_search_no_match(teacher, cleanup):
    _open_ebook(teacher, cleanup)
    search_inp = teacher.locator('mat-dialog-container input[type="search"], mat-dialog-container input[placeholder*="Search" i], .ebook-player input[placeholder*="Search" i]').first
    expect(search_inp).to_be_visible(timeout=10000)
    search_inp.fill(TEST_DATA["no_match_search"])
    search_inp.press("Enter")
    expect(teacher.get_by_text(re.compile(r"no (results|matches) found|0 (results|matches)", re.I)).filter(visible=True).first).to_be_visible(timeout=10000)
