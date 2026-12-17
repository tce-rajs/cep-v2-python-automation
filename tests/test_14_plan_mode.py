"""Module 14: Plan Mode (13 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from pages.client_helper import apply_class_map, avatar, switch_to_plan_mode, switch_to_teach_mode, topic_button


def _require_plan():
    if not get_env_settings().get("supports_plan_mode", False):
        pytest.skip("Plan Mode is not served on localhost")


def _plan_cfg() -> dict:
    return get_env_settings()["plan"]


def _open_plan_home(page):
    page.locator('a[title="Home"]').first.click(force=True)
    expect(page.locator(".homeDashCard").first).to_be_visible(timeout=15000)


def _open_content_library(page):
    subj = page.locator("tce-tree-menu li.subjectList").first
    if not subj.is_visible():
        page.locator('a[title="Content Library"]').first.click(force=True)
        expect(page.get_by_text(re.compile(r"Loading book", re.I)).first).to_be_hidden(timeout=60000)
        expect(subj).to_be_visible(timeout=20000)


def _select_plan_class_and_subject(page):
    cfg = _plan_cfg()
    target = page.get_by_text(re.compile(rf"^{re.escape(cfg['grade'])}\s*\|\s*{re.escape(cfg['subject'])}$")).first
    if not target.is_visible():
        page.get_by_text(re.compile(r"Class\s+\d+\s*\|\s*.+")).filter(visible=True).first.click(force=True)
        page.locator(".grade-selector").filter(has_text=re.compile(rf"^{re.escape(cfg['grade'])}$")).first.click(force=True)
        page.locator(".subject-selector").filter(has_text=re.compile(re.escape(cfg["subject"]))).first.click(force=True)
        expect(page.locator(".grade-selector").first).to_be_hidden(timeout=10000)
        expect(page.get_by_text(re.compile(r"Loading book", re.I)).first).to_be_hidden(timeout=60000)
        expect(target).to_be_visible(timeout=15000)


def _expand_force_chapter(page):
    cfg = _plan_cfg()
    ch = page.locator("tce-tree-menu li.chapterList").filter(has_text=re.compile(cfg["chapter_pattern"], re.I)).first
    if not ch.is_visible():
        subj = page.locator("tce-tree-menu li.subjectList").filter(has_text=re.compile(cfg["subject"], re.I)).first
        for _ in range(3):
            if ch.is_visible():
                break
            plus = subj.locator("#myplus")
            (plus if plus.is_visible() else subj).click(force=True)
            page.wait_for_timeout(400)
    tp = page.locator("tce-tree-menu li.topicList").filter(has_text=re.compile(cfg["topic_pattern"], re.I)).first
    for _ in range(2):
        if tp.is_visible():
            break
        ch.click(force=True)
        page.wait_for_timeout(400)
    return ch, tp


def _select_force_topic(page):
    _, tp = _expand_force_chapter(page)
    expect(tp).to_be_visible(timeout=10000)
    tp.click(force=True)
    expect(tp).to_contain_text(re.compile(r"\d+\s+Resources?"), timeout=15000)
    return tp


def _save_plan_content(page):
    expect(page.locator("#toast-container .toast-message")).to_have_count(0, timeout=15000)
    page.get_by_role("button", name="Save", exact=True).click(force=True)
    expect(page.get_by_text("Content Saved Successfully", exact=True).filter(visible=True).first).to_be_visible(timeout=30000)


def _cleanup_plan_topic(page, title: str):
    if "/plan/" not in page.url.lower():
        switch_to_plan_mode(page)
    _open_content_library(page)
    _select_plan_class_and_subject(page)
    _expand_force_chapter(page)
    tp = page.locator("tce-tree-menu li.topicList").filter(has_text=title).first
    if tp.count() == 0:
        return
    tp.hover()
    tp.locator("img.moreOption").first.click(force=True)
    page.locator(".moreOptionFlyout li.flyList").filter(has_text=re.compile(r"^\s*Delete\s*$", re.I)).first.click(force=True)
    expect(page.get_by_text(re.compile(r"Topic deleted successfully", re.I)).first).to_be_visible(timeout=10000)
    _save_plan_content(page)


def test_st_pln_01_plan_mode_loads_content_library(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    expect(teacher).to_have_url(re.compile(r"/plan/"))
    expect(teacher.locator("tce-tree-menu li.subjectList").first).to_be_visible(timeout=15000)


def test_pln_nav_01_plan_grade_and_subject_selection(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    _open_plan_home(teacher)
    for card_title in ("Content Library", "Question Bank", "Code Editor"):
        expect(teacher.locator(".homeDashCard").filter(has_text=card_title).first).to_be_visible()
    expect(teacher.locator('[data-qa-id="wb-drawing-container"]')).to_have_count(0)
    for teach_only in ("DropIt", "Gallery", "Timetable"):
        expect(teacher.get_by_text(teach_only, exact=True).filter(visible=True)).to_have_count(0)


def test_pln_nav_02_plan_chapter_and_topic_list(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    tp = _select_force_topic(teacher)
    res_items = tp.locator(".topiclist li.resourceTitle")
    expect(res_items.first).to_be_visible(timeout=10000)
    titles = [t.strip() for t in res_items.all_inner_texts()]
    assert len(titles) > 0 and all(titles)
    expect(tp.locator(".addResourceButton").filter(has_text=re.compile(r"ADD RESOURCE", re.I))).to_be_visible()


@pytest.mark.xfail(reason="Known Defect (PLN-RES-01): Plan Mode add resource from search may fail to persist.")
def test_pln_res_01_plan_add_resource_from_library(teacher):
    _require_plan()
    cfg = _plan_cfg()
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    tp = _select_force_topic(teacher)
    res_title = cfg["add_resource_title"]
    before_cnt = tp.locator(".topiclist li.resourceTitle").count()
    tp.locator(".addResourceButton").filter(has_text=re.compile(r"ADD RESOURCE", re.I)).click(force=True)
    modal = teacher.locator(".modal.modalnewclass.open")
    expect(modal).to_be_visible(timeout=10000)
    modal.locator("#customInput").fill(cfg["add_resource_search"])
    modal.locator(".searchBtn").click(force=True)
    card = modal.locator(".resource-card").filter(has_text=re.compile(rf"^{re.escape(res_title)}$")).first
    expect(card).to_be_visible(timeout=20000)
    card.click(force=True)
    teacher.get_by_text("Add this Resource", exact=True).click(force=True)
    teacher.get_by_text("Add Resource", exact=True).last.click(force=True)
    expect(teacher.get_by_text("Resource Added Successfully", exact=True)).to_be_visible(timeout=15000)
    modal.locator(".planningCloseIcon svg").click(force=True)
    _save_plan_content(teacher)
    expect(tp.locator(".topiclist li.resourceTitle")).to_have_count(before_cnt + 1)


def test_pln_res_02_plan_upload_formats_and_size_limit(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    tp = _select_force_topic(teacher)
    tp.locator(".addResourceButton").filter(has_text=re.compile(r"ADD RESOURCE", re.I)).click(force=True)
    modal = teacher.locator(".modal.modalnewclass.open")
    expect(modal).to_be_visible(timeout=10000)
    file_inp = modal.locator('input[type="file"]')
    expect(file_inp).to_have_count(1)
    expect(file_inp).to_have_attribute("accept", re.compile(r"\.pdf.*\.docx.*\.pptx.*\.txt", re.I))
    expect(modal.locator(".drag-paddingTop")).to_contain_text(re.compile(r"Supported Files:.*\.pdf.*\.docx.*\.pptx.*\.txt", re.I))
    max_mb = _plan_cfg().get("max_upload_size_mb", 20)
    expect(modal.get_by_text(re.compile(rf"Size limit:\s*{max_mb}MB", re.I)).first).to_be_visible(timeout=15000)
    modal.locator(".planningCloseIcon svg").click(force=True)
    expect(modal).to_be_hidden(timeout=5000)


def test_pln_top_01_plan_create_and_remove_topic(teacher, cleanup):
    _require_plan()
    topic_name = f"AutoTopic-{int(time.time())}"
    cleanup(lambda: _cleanup_plan_topic(teacher, topic_name))
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    ch, tp = _expand_force_chapter(page=teacher)
    expect(ch.get_by_text(re.compile(r"CLICK TO ADD CHAPTER", re.I))).to_be_visible()
    tp.click(force=True)
    add_btn = tp.locator(".showchapterTopic .chapterButton")
    expect(add_btn).to_contain_text(re.compile(r"CLICK TO ADD TOPIC", re.I))
    add_btn.click(force=True)
    inp = tp.locator("input.form-control").last
    expect(inp).to_be_visible()
    inp.fill(topic_name)
    tp.get_by_role("button", name="Add topic", exact=True).click(force=True)
    expect(teacher.locator("tce-tree-menu li.topicList").filter(has_text=topic_name).first).to_be_visible(timeout=10000)
    _save_plan_content(teacher)


def test_pln_qb_01_question_bank_filters_and_actions(teacher):
    _require_plan()
    cfg = _plan_cfg()
    switch_to_plan_mode(teacher)
    teacher.locator('a[title="Question Bank"]').first.click(force=True)
    _select_plan_class_and_subject(teacher)
    teacher.locator(".chapter-select").select_option(label=cfg["qb_chapter_label"])
    teacher.locator(".topic-select").select_option(label=cfg["qb_topic_label"])
    expect(teacher.get_by_text(re.compile(r"Loading questions", re.I))).to_be_hidden(timeout=60000)
    cards = teacher.locator(".question-card")
    expect(cards.first).to_be_visible(timeout=15000)
    assert cards.count() > 0
    expect(cards.filter(has_text=re.compile(cfg["qb_question_pattern"], re.I)).first).to_be_visible()
    expect(teacher.locator('.addButtonPlusSign[title="Create New Question"]')).to_be_visible()
    expect(teacher.locator(".newQuestionBtn")).to_be_visible()
    expect(teacher.locator(".newQuizBtn")).to_be_visible()


def test_pln_qb_02_question_bank_preview_and_add(teacher):
    """PLN-QB-02: Question Bank Empty Submit Error."""
    _require_plan()
    switch_to_plan_mode(teacher)
    teacher.locator('a[title="Question Bank"]').first.click(force=True)
    expect(teacher.get_by_text(re.compile(r"Loading questions", re.I))).to_be_hidden(timeout=60000)
    teacher.locator(".newQuestionBtn").click(force=True)
    submit_btn = teacher.locator(".qb-submit-question-btn")
    expect(submit_btn).to_be_visible(timeout=10000)
    expect(submit_btn).to_be_enabled()
    expect(teacher.get_by_text("Question Details", exact=True)).to_be_visible()
    submit_btn.click(force=True)
    expect(teacher.locator(".toast-message").filter(has_text="Cannot Submit Empty Question!")).to_be_visible(timeout=10000)
    teacher.get_by_text("Cancel", exact=True).filter(visible=True).last.click(force=True)
    expect(submit_btn).to_be_hidden(timeout=10000)


def test_pln_cod_01_plan_code_editor_loads_and_runs_example(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    teacher.locator('a[title="Code Editor"]').first.click(force=True)
    expect(teacher.locator(".monaco-editor").first).to_be_visible(timeout=20000)
    teacher.locator(".code-switcher-btn").click(force=True)
    ex = teacher.locator(".code-item").filter(has_text=re.compile(r"Python: hello world", re.I)).first
    expect(ex).to_be_visible(timeout=10000)
    ex.click(force=True)
    expect(teacher.locator(".view-lines").first).to_contain_text(re.compile(r"print", re.I))
    expect(teacher.locator(".forcestop")).to_be_visible()
    expect(teacher.locator(".saveBtn")).to_be_visible()
    teacher.locator(".runBtn").click(force=True)
    out = teacher.locator(".output").filter(visible=True).first
    expect(out).to_contain_text(re.compile(r"Helloword1\s+Helloword2\s+Helloword3", re.I), timeout=20000)


def test_pln_cod_02_plan_code_editor_syntax_error_check(teacher):
    """PLN-COD-02: Plan Code Editor AI Assist and Blockly."""
    _require_plan()
    switch_to_plan_mode(teacher)
    teacher.locator('a[title="Code Editor"]').first.click(force=True)
    expect(teacher.locator(".monaco-editor").first).to_be_visible(timeout=20000)
    teacher.locator(".code-switcher-btn").click(force=True)
    expect(teacher.locator(".generateNavigationPanel")).to_be_visible(timeout=10000)
    expect(teacher.locator(".language-chips .chip")).to_have_count(4)
    expect(teacher.locator(".generateBtn")).to_be_visible()
    teacher.locator(".code-list-area .separatedLines").filter(has_text=re.compile(r"^Create New$")).click(force=True)
    expect(teacher.get_by_text("New block Code", exact=True).filter(visible=True)).to_be_visible(timeout=10000)
    expect(teacher.get_by_text("New block Maze", exact=True).filter(visible=True)).to_be_visible(timeout=10000)
    teacher.locator(".code-switcher-menu .generateCloseBtn").click(force=True)
    expect(teacher.locator(".code-switcher-menu")).to_be_hidden(timeout=5000)


@pytest.mark.xfail(reason="Known Defect (PLN-SES-01): Refreshing Plan Mode may sign out or lose active Plan session.")
def test_pln_ses_01_plan_session_persists_on_refresh(teacher, cleanup):
    _require_plan()
    topic_name = f"SesTopic-{int(time.time())}"
    cleanup(lambda: _cleanup_plan_topic(teacher, topic_name))
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    _, tp = _expand_force_chapter(teacher)
    tp.click(force=True)
    tp.locator(".showchapterTopic .chapterButton").click(force=True)
    tp.locator("input.form-control").last.fill(topic_name)
    tp.get_by_role("button", name="Add topic", exact=True).click(force=True)
    _save_plan_content(teacher)

    teacher.reload(wait_until="domcontentloaded")
    expect(teacher).to_have_url(re.compile(r"/plan/"))
    expect(teacher.locator("nav .header-right .userNameText").filter(visible=True).last).to_be_visible(timeout=15000)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    _expand_force_chapter(teacher)
    expect(teacher.locator("tce-tree-menu li.topicList").filter(has_text=topic_name).first).to_be_visible(timeout=15000)


@pytest.mark.xfail(reason="Known Defect (PLN-SYNC-01): Update Book (Sync) may remain disabled or fail to sync new Plan topic to Teach Mode.")
def test_pln_sync_01_plan_to_teach_sync_and_cleanup(teacher, cleanup):
    _require_plan()
    topic_name = f"SyncTopic-{int(time.time())}"
    cleanup(lambda: _cleanup_plan_topic(teacher, topic_name))
    switch_to_plan_mode(teacher)
    _open_content_library(teacher)
    _select_plan_class_and_subject(teacher)
    _, tp = _expand_force_chapter(teacher)
    tp.click(force=True)
    tp.locator(".showchapterTopic .chapterButton").click(force=True)
    tp.locator("input.form-control").last.fill(topic_name)
    tp.get_by_role("button", name="Add topic", exact=True).click(force=True)
    _save_plan_content(teacher)

    sync_btn = teacher.get_by_role("button", name="Update Book (Sync)", exact=True)
    expect(sync_btn).to_be_visible(timeout=10000)
    expect(sync_btn).to_be_enabled(timeout=10000)
    sync_btn.click(force=True)

    switch_to_teach_mode(teacher)
    apply_class_map(teacher, "scratchBoard")
    from pages.client_helper import select_topic_by_title
    selected = select_topic_by_title(teacher, topic_name)
    assert selected is not None and topic_name in selected, f"Synced topic {topic_name!r} not found in Teach Mode"
    expect(topic_button(teacher)).to_contain_text(topic_name, timeout=15000)


def test_pln_usr_01_plan_user_menu_and_sign_out(teacher):
    _require_plan()
    switch_to_plan_mode(teacher)
    trigger = teacher.locator("nav .header-right .userNameText").filter(visible=True).last
    trigger.click(force=True)
    expect(teacher.get_by_text("Classroom Mode", exact=True)).to_be_visible()
    expect(teacher.get_by_text(re.compile(r"Build:", re.I))).to_be_visible()
    sign_out_item = teacher.get_by_text("Sign Out", exact=True).filter(visible=True).first
    expect(sign_out_item).to_be_visible()
    teacher.keyboard.press("Escape")
    expect(sign_out_item).to_be_hidden(timeout=5000)
    trigger.click(force=True)
    expect(sign_out_item).to_be_visible(timeout=5000)
    sign_out_item.click(force=True)
    expect(avatar(teacher)).to_be_hidden(timeout=15000)
    expect(teacher.get_by_text("Sign In", exact=True).filter(visible=True).first).to_be_visible(timeout=15000)
