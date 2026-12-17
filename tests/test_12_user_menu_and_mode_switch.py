"""Module 12: Teach - User Menu & Mode Switch (8 tests)."""
import re
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import get_credentials
from pages.client_helper import (
    add_text_box,
    board_paths,
    class_button,
    click_visual,
    delete_text,
    expect_guest_mode,
    open_user_menu,
    sign_out,
    switch_to_plan_mode,
    switch_to_teach_mode,
    topic_button,
)


def _q(page, qa_id: str):
    return page.locator(f'[data-qa-id="{qa_id}"]')


def _close_profile_dialogs(page):
    for qid in ("user-profile-pin-cancel-btn", "user-profile-pwd-cancel-btn"):
        btn = _q(page, qid).first
        if btn.is_visible():
            click_visual(page, btn)
    page.keyboard.press("Escape")


def test_smk_usr_01_profile_shows_name_and_user_id(teacher):
    creds = get_credentials()
    open_user_menu(teacher)
    trigger = _q(teacher, "toolbar-profile-trigger")
    header_name = re.sub(r"\s+", " ", trigger.inner_text()).strip()
    assert header_name != ""
    click_visual(teacher, trigger)
    click_visual(teacher, _q(teacher, "user-profile-tab-profile"))
    expect(teacher.get_by_role("tab", name=re.compile(r"profile", re.I)).first).to_have_attribute("aria-selected", "true")
    expect(teacher.get_by_text(re.compile(re.escape(header_name), re.I)).first).to_be_visible()
    assert creds.get("username"), "ENVIRONMENT: USERNAME is required for Profile User ID verification"
    expect(teacher.get_by_text(re.compile(re.escape(creds["username"]), re.I)).first).to_be_visible()
    expect(_q(teacher, "user-profile-open-change-pin")).to_be_visible()
    teacher.keyboard.press("Escape")


@pytest.mark.xfail(reason="Known Defect (SMK-USR-02): Account tab may display empty/truncated Preferred Resource Type or Subjects.")
def test_smk_usr_02_account_shows_preferred_resources_and_subjects(teacher):
    open_user_menu(teacher)
    click_visual(teacher, _q(teacher, "toolbar-profile-trigger"))
    click_visual(teacher, _q(teacher, "user-profile-tab-account"))
    account = teacher.locator("app-user-account-tab").filter(visible=True).first
    expect(account).to_contain_text(re.compile(r"Prefer+ed Resource Type", re.I))
    expect(account).to_contain_text(re.compile(r"Subjects", re.I))
    txt = account.inner_text()
    m_res = re.search(r"Prefer+ed Resource Type\s*[:\n]\s*(.+)", txt, re.I)
    m_sub = re.search(r"Subjects\s*[:\n]\s*(.+)", txt, re.I)
    assert m_res and re.match(r"^[A-Z][\w ]+,\s*[A-Z]", m_res.group(1).strip())
    assert m_sub and re.match(r"^[A-Z][\w&]+", m_sub.group(1).strip())


def test_smk_usr_03_change_pin_mismatch_and_match_validation(teacher, cleanup):
    cleanup(lambda: _close_profile_dialogs(teacher))
    pin = get_credentials()["pin"]
    open_user_menu(teacher)
    click_visual(teacher, _q(teacher, "toolbar-profile-trigger"))
    click_visual(teacher, _q(teacher, "user-profile-tab-profile"))
    click_visual(teacher, _q(teacher, "user-profile-open-change-pin"))

    for i in range(5):
        _q(teacher, f"user-profile-current-pin-input-{i}").fill(pin[i])
        _q(teacher, f"user-profile-new-pin-input-{i}").fill(pin[i])
        mismatch_digit = "9" if pin[i] != "9" else "8"
        _q(teacher, f"user-profile-repeat-pin-input-{i}").fill(mismatch_digit if i == 4 else pin[i])

    save_btn = _q(teacher, "user-profile-pin-save-btn")
    expect(save_btn).to_be_disabled()

    _q(teacher, "user-profile-repeat-pin-input-4").fill(pin[4])
    expect(save_btn).to_be_enabled()


def test_smk_usr_04_change_password_mismatch_guard(teacher, cleanup):
    cleanup(lambda: _close_profile_dialogs(teacher))
    open_user_menu(teacher)
    click_visual(teacher, _q(teacher, "toolbar-profile-trigger"))
    click_visual(teacher, _q(teacher, "user-profile-tab-profile"))
    click_visual(teacher, _q(teacher, "user-profile-open-change-password"))

    _q(teacher, "user-profile-current-pwd-input").fill("Current@123")
    _q(teacher, "user-profile-new-pwd-input").fill("NewPass@123")
    rep = _q(teacher, "user-profile-repeat-pwd-input")
    rep.fill("Mismatch@123")
    rep.press("Tab")
    expect(_q(teacher, "user-profile-pwd-form")).to_contain_text(re.compile(r"doesn.t match|does not match", re.I))
    expect(_q(teacher, "user-profile-pwd-save-btn")).to_be_disabled()


def test_smk_usr_07_help_support_and_about_tabs(teacher, cleanup):
    """SMK-USR-07: Build Version Matches Header."""
    def _close_about():
        cls_btn = teacher.get_by_role("button", name=re.compile(r"close", re.I)).filter(visible=True).first
        if cls_btn.is_visible():
            cls_btn.click(force=True)

    cleanup(_close_about)
    header_ver = re.sub(r"^v\s*", "", teacher.locator('[data-qa-id="wb-header-version-text"]').inner_text().strip(), flags=re.I)
    open_user_menu(teacher)
    click_visual(teacher, _q(teacher, "toolbar-profile-build-btn"))
    expect(teacher.get_by_text(re.compile(re.escape(header_ver), re.I)).first).to_be_visible(timeout=10000)
    close_btn = teacher.get_by_role("button", name=re.compile(r"close", re.I)).filter(visible=True).first
    expect(close_btn).to_be_visible()
    close_btn.click(force=True)


@pytest.mark.class_map("scratchBoard")
def test_st_usr_02_virtual_keyboard_toggle_in_user_menu(teacher, cleanup):
    open_user_menu(teacher)
    toggle = _q(teacher, "toolbar-profile-keyboard-toggle")
    expect(toggle).to_be_visible()
    orig_checked = toggle.is_checked()

    def _restore_kb():
        open_user_menu(teacher)
        t = _q(teacher, "toolbar-profile-keyboard-toggle")
        if t.is_checked() != orig_checked:
            t.dispatch_event("click")
        teacher.keyboard.press("Escape")

    cleanup(_restore_kb)
    if not orig_checked:
        toggle.dispatch_event("click")
    teacher.keyboard.press("Escape")

    tb = add_text_box(teacher, "", 450, 280)
    cleanup(lambda: delete_text(teacher, tb))
    tb.locator('[contenteditable="true"]').first.click()
    kb = teacher.locator(".simple-keyboard").first
    expect(kb).to_be_visible(timeout=10000)
    for ch in ("s", "m", "o", "k", "e"):
        teacher.locator(f'.simple-keyboard .hg-button[data-skbtn="{ch}"]').first.click()
    expect(tb.locator('[contenteditable="true"]').first).to_contain_text("smoke")


@pytest.mark.skip(reason="BLOCKED (SMK-USR-09): QA USER_FEEDBACK feature switch is not enabled.")
@pytest.mark.class_map("scratchBoard")
def test_smk_usr_09_change_pin_commit_and_relogin():
    pass


def test_st_usr_01_switch_teach_and_plan_keeps_context(teacher):
    if not get_env_settings().get("supports_plan_mode", True):
        pytest.skip("Plan Mode is not served on localhost")
    before_class = re.sub(r"\s+", " ", class_button(teacher).inner_text()).strip()
    before_topic = re.sub(r"\s+", " ", topic_button(teacher).inner_text()).strip()
    before_board = board_paths(teacher).count()

    switch_to_plan_mode(teacher)
    expect(teacher).to_have_url(re.compile(r"/plan/"), timeout=20000)
    for label in ("Content Library", "Question Bank", "Code Editor"):
        expect(teacher.get_by_role("button", name=re.compile(label, re.I)).first).to_be_visible(timeout=10000)

    switch_to_teach_mode(teacher)
    expect(teacher).to_have_url(re.compile(r"/teach/"), timeout=20000)
    assert re.sub(r"\s+", " ", class_button(teacher).inner_text()).strip() == before_class
    assert re.sub(r"\s+", " ", topic_button(teacher).inner_text()).strip() == before_topic
    assert board_paths(teacher).count() == before_board

    sign_out(teacher)
    expect_guest_mode(teacher)
