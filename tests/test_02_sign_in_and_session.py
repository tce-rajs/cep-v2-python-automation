"""Module 2: Teach - Header (Logout Runner) & Session (14 tests)."""
import os
import re
import time
import pytest
from playwright.sync_api import expect

from config.test_data import TEST_DATA, get_credentials
from pages.client_helper import (
    apply_class_map,
    avatar,
    class_button,
    delete_path,
    draw_stroke,
    expect_guest_mode,
    guest_banner,
    open_pin_screen,
    open_user_menu,
    pin_error,
    select_class_by_ui,
    select_topic_by_index,
    sign_in_toggle,
    sign_in_with_password,
    sign_in_with_pin,
    sign_out,
    svg_board,
    topic_button,
    type_pin,
    wait_for_board_save,
    wait_for_board_to_settle,
)


def _ensure_logout_runner(page):
    runner = page.locator('[data-qa-id="floating-signout-trigger-btn"]')
    if not runner.is_visible():
        drawer_btn = page.locator('[data-qa-id="playlist-drawer-btn"]')
        if drawer_btn.is_visible():
            drawer_btn.click(force=True)
    expect(runner).to_be_visible(timeout=10000)
    return runner


def _countdown_number(locator) -> int | None:
    txt = (locator.inner_text() or "").strip()
    m = re.search(r"\d+", txt)
    return int(m.group(0)) if m else None


def test_st_auth_01_teacher_pin_sign_in(guest_page):
    creds = get_credentials()
    auth_requests = []

    def _on_req(req):
        if req.method.upper() == "POST" and re.search(r"auth|login|sso|token|pin", req.url, re.I):
            auth_requests.append(req.url)

    guest_page.on("request", _on_req)
    sign_in_with_pin(guest_page, creds["pin"])
    assert len(auth_requests) > 0, "Expected at least one auth POST request during PIN sign-in"
    expect(guest_banner(guest_page)).to_be_hidden()
    expect(class_button(guest_page)).to_contain_text(re.compile(r"Class\s*\d+.*\|\s*\S+", re.I), timeout=20000)
    expect(topic_button(guest_page)).to_be_visible()
    expect(guest_page.locator('[data-qa-id="playlist-drawer-btn"]')).to_be_visible()

    open_user_menu(guest_page)
    if creds.get("username"):
        expect(guest_page.get_by_text(re.compile(re.escape(creds["username"]), re.I)).first).to_be_visible()
    guest_page.keyboard.press("Escape")
    sign_out(guest_page)


def test_st_auth_02_invalid_teacher_pin_keeps_guest_mode(guest_page):
    creds = get_credentials()
    open_pin_screen(guest_page)
    type_pin(guest_page, creds["invalid_pin"])
    expect(pin_error(guest_page)).to_contain_text(re.compile(r"invalid", re.I), timeout=10000)
    guest_page.wait_for_timeout(5000)
    expect(avatar(guest_page)).to_be_hidden()
    expect(sign_in_toggle(guest_page)).to_be_visible()


def test_st_auth_03_password_sign_in_opens_teach_mode(guest_page):
    creds = get_credentials()
    sign_in_with_password(guest_page, creds["school_search"], creds["school"], creds["username"], creds["password"])
    expect(guest_banner(guest_page)).to_be_hidden()
    expect(class_button(guest_page)).to_contain_text(re.compile(r"Class\s*\d+.*\|\s*\S+", re.I), timeout=20000)
    sign_out(guest_page)


def test_st_auth_04_sign_out_returns_to_clean_guest_board(guest_page, cleanup):
    creds = get_credentials()
    sign_in_with_pin(guest_page, creds["pin"])
    apply_class_map(guest_page, "scratchBoard")
    wait_for_board_to_settle(guest_page)
    stroke = draw_stroke(guest_page, (320, 420), (460, 465))
    d = stroke.get_attribute("d")
    wait_for_board_save(guest_page)

    def _cleanup_scratch():
        sign_in_with_pin(guest_page, creds["pin"])
        apply_class_map(guest_page, "scratchBoard")
        saved_teacher = svg_board(guest_page).locator(f'path[d="{d}"]')
        if saved_teacher.count() > 0:
            delete_path(guest_page, saved_teacher)
            wait_for_board_save(guest_page)
        sign_out(guest_page)

    cleanup(_cleanup_scratch)
    sign_out(guest_page)
    wait_for_board_to_settle(guest_page)
    saved = svg_board(guest_page).locator(f'path[d="{d}"]')
    for _ in range(6):
        expect(saved).to_have_count(0)
        guest_page.wait_for_timeout(500)


def test_smk_auth_06_last_selected_topic_restores_after_relogin(guest_page):
    creds = get_credentials()
    sign_in_with_pin(guest_page, creds["pin"])
    assert select_class_by_ui(guest_page, "Class 9", "A", "Science")
    chosen = select_topic_by_index(guest_page, 0, 1) or select_topic_by_index(guest_page, 0, 0)
    assert chosen
    expected_topic = re.sub(r"\s+", " ", topic_button(guest_page).inner_text()).strip()
    sign_out(guest_page)
    sign_in_with_pin(guest_page, creds["pin"])
    expect(class_button(guest_page)).to_contain_text(re.compile(r"Class\s*9\s*A.*Science", re.I), timeout=20000)
    expect(topic_button(guest_page)).to_have_text(expected_topic, timeout=20000)
    sign_out(guest_page)


@pytest.mark.skip(reason="BLOCKED: Lockout threshold confirmation (PC-06) and disposable account pending.")
def test_tm_auth_02_incorrect_password_lockout():
    pass


@pytest.mark.skipif(os.environ.get("RUN_LONG_TIMEOUT_TESTS") != "1", reason="Long timeout test (set RUN_LONG_TIMEOUT_TESTS=1)")
def test_tm_auth_05_inactivity_warning_after_4min_idle(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    guest_page.wait_for_timeout(260000)
    warning = guest_page.get_by_role("dialog").filter(has_text=re.compile(r"inactivity|inactive|session\s+(?:timeout|expir)", re.I))
    expect(warning).to_be_visible(timeout=15000)


@pytest.mark.skipif(os.environ.get("RUN_LONG_TIMEOUT_TESTS") != "1", reason="Long timeout test (set RUN_LONG_TIMEOUT_TESTS=1)")
def test_tm_auth_06_direct_sign_out_after_40min_limit(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    expect(guest_banner(guest_page)).to_be_visible(timeout=42 * 60 * 1000)


@pytest.mark.xfail(reason="Known Defect (SMK-AUTH-05): Reloading Teach Mode signs out to Guest Mode.")
def test_smk_auth_05_session_on_screen_refresh(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    apply_class_map(guest_page, "scratchBoard")
    before_class = re.sub(r"\s+", " ", class_button(guest_page).inner_text()).strip()
    before_topic = re.sub(r"\s+", " ", topic_button(guest_page).inner_text()).strip()
    guest_page.reload(wait_until="domcontentloaded")
    expect(avatar(guest_page)).to_be_visible(timeout=30000)
    assert re.sub(r"\s+", " ", class_button(guest_page).inner_text()).strip() == before_class
    assert re.sub(r"\s+", " ", topic_button(guest_page).inner_text()).strip() == before_topic


def test_smk_auth_07_auto_sign_out_after_countdown(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    runner = _ensure_logout_runner(guest_page)
    runner.click(force=True)
    countdown = guest_page.locator('[data-qa-id="floating-signout-timer-cancel-btn"]')
    expect(countdown).to_be_visible(timeout=5000)
    first_val = _countdown_number(countdown)
    assert first_val is not None, "Expected numeric countdown on auto sign-out timer"
    decreased = False
    deadline = time.time() + 12
    while time.time() < deadline:
        cur_val = _countdown_number(countdown)
        if cur_val is not None and cur_val < first_val:
            decreased = True
            break
        if not countdown.is_visible():
            decreased = True
            break
        guest_page.wait_for_timeout(300)
    assert decreased, f"Auto sign-out countdown did not decrease from {first_val}"
    expect_guest_mode(guest_page)


def test_smk_auth_08_cancel_logout_countdown_keeps_session(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    runner = _ensure_logout_runner(guest_page)
    runner.click(force=True)
    cancel_btn = guest_page.locator('[data-qa-id="floating-signout-timer-cancel-btn"]')
    expect(cancel_btn).to_be_visible(timeout=5000)
    cancel_btn.click(force=True)
    expect(cancel_btn).to_be_hidden(timeout=5000)
    guest_page.wait_for_timeout(10000)
    expect(avatar(guest_page)).to_be_visible()
    sign_out(guest_page)


def test_tm_auth_01_password_rejects_unknown_user(guest_page):
    creds = get_credentials()
    open_pin_screen(guest_page)
    guest_page.locator('[data-qa-id="login-pin-password-link"]').click()
    guest_page.locator('[data-qa-id="login-pwd-school-select"]').click()
    guest_page.keyboard.type(creds["school_search"], delay=40)
    option = guest_page.locator(".ng-option").filter(has_text=re.compile(re.escape(creds["school"]), re.I)).first
    expect(option).to_be_visible(timeout=15000)
    option.click()
    guest_page.locator('[data-qa-id="login-pwd-username-input"]').fill(TEST_DATA["unknown_user_id"])
    guest_page.locator('[data-qa-id="login-pwd-password-input"]').fill(TEST_DATA["unknown_password"])
    guest_page.locator('[data-qa-id="login-pwd-submit-button"]').click()
    error_box = guest_page.locator('[data-qa-id="login-pwd-error-message"]')
    expect(error_box).to_be_visible(timeout=10000)
    guest_page.wait_for_timeout(10000)
    expect(avatar(guest_page)).to_be_hidden()


def test_tm_auth_03_empty_sign_in_guard(guest_page):
    open_pin_screen(guest_page)
    guest_page.locator('[data-qa-id="login-pin-password-link"]').click()
    submit = guest_page.locator('[data-qa-id="login-pwd-submit-button"]')
    expect(submit).to_be_disabled()

    lang_select = guest_page.locator("select#language")
    expect(lang_select).to_be_visible()
    expect(guest_page.locator("body")).to_contain_text(re.compile(r"qwerty", re.I))
    lang_select.select_option(label="Hindi")
    expect(lang_select).to_have_value("hindi")
    expect(guest_page.locator("body")).to_contain_text("१२३", timeout=5000)
    lang_select.select_option(label="English")
    expect(lang_select).to_have_value("default")
    expect(guest_page.locator("body")).to_contain_text(re.compile(r"qwerty", re.I), timeout=5000)

    sign_in_toggle(guest_page).click()
    expect(guest_page.locator('[data-qa-id="login-auth-modal-container"]')).not_to_have_class(
        re.compile(r"login-modal-outer--active"), timeout=10000
    )
    expect_guest_mode(guest_page)


@pytest.mark.skipif(os.environ.get("RUN_LONG_TIMEOUT_TESTS") != "1", reason="Long timeout test (set RUN_LONG_TIMEOUT_TESTS=1)")
def test_tm_auth_04_active_session_refreshes_4min(guest_page):
    sign_in_with_pin(guest_page, get_credentials()["pin"])
    drawer_btn = guest_page.locator('[data-qa-id="playlist-drawer-btn"]')
    for _ in range(5):
        guest_page.wait_for_timeout(120000)
        if drawer_btn.is_visible():
            drawer_btn.click(force=True)
        expect(avatar(guest_page)).to_be_visible()
    sign_out(guest_page)
