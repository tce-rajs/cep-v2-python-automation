"""Module 1: Without Login & Teach - Header (5 tests)."""
from datetime import datetime
import re
import time
from playwright.sync_api import expect

from config.test_data import get_env
from pages.client_helper import board_paths, draw_stroke, expect_guest_mode


def _parse_header_minutes(text: str) -> int | None:
    m = re.search(r"(\d{1,2})\s*:\s*(\d{2})\s*(AM|PM)", text or "", re.I)
    if not m:
        return None
    hour12 = int(m.group(1)) % 12
    is_pm = m.group(3).upper() == "PM"
    return (hour12 + (12 if is_pm else 0)) * 60 + int(m.group(2))


def _toolbar_side(page) -> str:
    is_left = page.locator(".toolbar-container.left").is_visible()
    is_right = page.locator(".toolbar-container.right").is_visible()
    assert is_left != is_right, "Floating toolbar must be docked on either left or right"
    return "left" if is_left else "right"


def _poll_toolbar_side(page, expected_side: str, timeout_sec: float = 5.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        is_left = page.locator(".toolbar-container.left").is_visible()
        is_right = page.locator(".toolbar-container.right").is_visible()
        if is_left != is_right and ("left" if is_left else "right") == expected_side:
            return
        page.wait_for_timeout(150)
    assert _toolbar_side(page) == expected_side


def test_st_app_01_default_guest_mode_launch(guest_page):
    expect_guest_mode(guest_page)
    overlay = guest_page.locator("text=/connection error|unable to connect|no internet/i").first
    deadline = time.time() + 15
    while time.time() < deadline:
        assert not overlay.is_visible(), "Connection error overlay appeared on guest mode launch"
        guest_page.wait_for_timeout(500)

    before = board_paths(guest_page).count()
    draw_stroke(guest_page)
    expect(board_paths(guest_page)).to_have_count(before + 1)


def test_st_app_02_logo_and_build_version(guest_page):
    logo = guest_page.locator('[data-qa-id="wb-header-logo-image"]')
    version = guest_page.locator('[data-qa-id="wb-header-version-text"]')
    expect(logo).to_be_visible()
    tag_name = logo.evaluate("el => el.tagName")
    if tag_name != "IMG":
        bg = logo.evaluate("el => getComputedStyle(el).backgroundImage")
        assert bg and bg != "none", f"Expected logo backgroundImage, got {bg!r}"

    expect(version).to_be_visible()
    expect(version).to_have_text(re.compile(r"^v\s*\d+\.\d+\.\d+", re.I))
    expected_build = get_env("EXPECTED_BUILD", required=False)
    if expected_build and expected_build.upper() != "N/A":
        displayed = re.sub(r"\s+", " ", version.inner_text()).strip()
        assert displayed == expected_build, f"Expected build {expected_build!r}, got {displayed!r}"


def test_smk_app_02b_header_date_and_time(guest_page):
    cal = guest_page.locator('[data-qa-id="wb-header-calendar-container"]')
    shown_text = re.sub(r"\s+", " ", cal.inner_text()).strip()
    shown_min = _parse_header_minutes(shown_text)
    assert shown_min is not None, f"Header time not readable: {shown_text}"

    now = datetime.now()
    local_min = now.hour * 60 + now.minute
    diff = min(abs(shown_min - local_min), 1440 - abs(shown_min - local_min))
    assert diff <= 2, f"Header time differs by {diff} minutes ({shown_text})"

    date_match = re.search(r"([A-Za-z]{3}),\s*([A-Za-z]{3})\s+(\d{1,2})", shown_text)
    assert date_match is not None, f"Header date not readable: {shown_text}"
    shown_date = f"{date_match.group(1)}, {date_match.group(2)} {int(date_match.group(3))}"
    expected_date = f"{now.strftime('%a, %b')} {now.day}"
    assert shown_date == expected_date, f"Header date {shown_date!r} != local {expected_date!r}"


def test_smk_app_03_header_clock_updates(guest_page):
    cal = guest_page.locator('[data-qa-id="wb-header-calendar-container"]')
    start_min = _parse_header_minutes(cal.inner_text())
    assert start_min is not None

    deadline = time.time() + 70
    while time.time() < deadline:
        cur_min = _parse_header_minutes(cal.inner_text())
        if cur_min != start_min:
            return
        guest_page.wait_for_timeout(2000)
    raise AssertionError("Header clock minute did not advance within 70 seconds")


def test_smk_app_04_toolbar_left_right_dock_toggle(guest_page):
    start_side = _toolbar_side(guest_page)
    opposite_side = "right" if start_side == "left" else "left"
    dock_btn = guest_page.locator(".leftRightBtn.left button, .leftRightBtn.right button").first

    dock_btn.click(force=True)
    _poll_toolbar_side(guest_page, opposite_side)

    dock_btn.click(force=True)
    _poll_toolbar_side(guest_page, start_side)
