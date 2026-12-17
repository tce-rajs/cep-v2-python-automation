"""Module 16: Continuous User Activity Session Tests (5 / 10 / 15 min)."""
from datetime import datetime
import re
import time
import pytest
from playwright.sync_api import expect

from config.test_data import get_credentials
from pages.client_helper import (
    activate_tool,
    avatar,
    class_button,
    guest_banner,
    sign_in_with_pin,
    sign_out,
    svg_board,
    topic_button,
)

REFRESH_URL_RE = re.compile(r"/sso/(extend|token|refresh)\b", re.I)
EXTEND_URL_RE = re.compile(r"/sso/extend\b", re.I)
TOKEN_URL_RE = re.compile(r"/sso/token\b", re.I)
REVOKE_URL_RE = re.compile(r"/sso/revoke\b", re.I)
AUTH_HOST_RE = re.compile(r"/(?:tce-auth-api|sso|auth)/", re.I)
INACTIVITY_RE = re.compile(r"inactivity|inactive|session\s*(?:timeout|expir)|logged out|log out", re.I)


def _track_session_network(page) -> dict:
    tracker = {
        "active": False,
        "extend_ok": [],
        "token_ok": [],
        "refresh_failures": [],
        "revokes": [],
        "auth_failures": [],
    }

    def _on_response(resp):
        if not tracker["active"]:
            return
        url = resp.url
        method = resp.request.method.upper()
        status = resp.status
        now = datetime.now().isoformat()
        if method == "POST" and EXTEND_URL_RE.search(url):
            if 200 <= status < 300:
                tracker["extend_ok"].append(now)
            else:
                tracker["refresh_failures"].append(f"extend {status} {url}")
        elif method == "POST" and TOKEN_URL_RE.search(url):
            if 200 <= status < 300:
                tracker["token_ok"].append(now)
            else:
                tracker["refresh_failures"].append(f"token {status} {url}")
        elif REFRESH_URL_RE.search(url) and status >= 400:
            tracker["refresh_failures"].append(f"refresh {status} {url}")
        if method == "DELETE" and REVOKE_URL_RE.search(url):
            tracker["revokes"].append(f"{status} {url}")
        if status == 401 or (status == 403 and AUTH_HOST_RE.search(url)):
            tracker["auth_failures"].append(f"{status} {method} {url}")

    def _on_req_failed(req):
        if tracker["active"] and REFRESH_URL_RE.search(req.url):
            tracker["refresh_failures"].append(f"reqfailed {req.url} ({req.failure})")

    page.on("response", _on_response)
    page.on("requestfailed", _on_req_failed)
    return tracker


def _read_auth_state_snapshot(page) -> dict:
    cookies = page.context.cookies()
    has_ctoken_cookie = any(
        re.match(r"^(?:ctoken|access_token|jsessionid)$", c.get("name", ""), re.I) and bool(c.get("value"))
        for c in cookies
    )
    storage = page.evaluate(
        """() => ({
            hasSessionToken: Boolean(sessionStorage.getItem('token')),
            hasRefreshToken: Boolean(sessionStorage.getItem('refreshToken')),
            hasLocalUser: Boolean(localStorage.getItem('user'))
        })"""
    )
    return {
        "has_ctoken_cookie": has_ctoken_cookie,
        **storage,
        "has_any_token": has_ctoken_cookie or (
            storage["hasSessionToken"] and storage["hasRefreshToken"] and storage["hasLocalUser"]
        ),
    }


def _toggle_contents_and_verify(page):
    popup = page.locator('[data-qa-id="playlist-chapter-tp-popup"]')
    topic_button(page).click(force=True)
    expect(popup).to_be_visible(timeout=5000)
    topic_button(page).click(force=True)
    expect(popup).to_be_hidden(timeout=5000)


def _perform_user_activity_tick(page, tick_index: int) -> None:
    mode = tick_index % 3
    box = svg_board(page).bounding_box()
    if mode == 0:
        activate_tool(page, "gtPen")
        if box:
            page.mouse.move(box["x"] + 220, box["y"] + 220)
            page.mouse.move(box["x"] + 340, box["y"] + 260)
        activate_tool(page, "gtSelect")
    elif mode == 1:
        btn = page.locator('[data-qa-id="playlist-drawer-btn"]')
        btn.click(force=True)
        page.keyboard.press("Tab")
        page.wait_for_timeout(250)
        btn.click(force=True)
    else:
        _toggle_contents_and_verify(page)
        if box:
            page.mouse.move(box["x"] + 280, box["y"] + 240)


def _assert_session_active(page, tracker: dict, baseline_class: str, baseline_topic: str, min_refreshes: int = 0) -> None:
    assert tracker["revokes"] == [], f"Unexpected /sso/revoke: {tracker['revokes']}"
    assert tracker["refresh_failures"] == [], f"Refresh failures: {tracker['refresh_failures']}"
    assert tracker["auth_failures"] == [], f"Auth 401/403 failures: {tracker['auth_failures']}"
    expect(avatar(page)).to_be_visible(timeout=10000)
    expect(guest_banner(page)).to_be_hidden()
    inactivity_modals = page.locator('[role="dialog"], .modal, .cdk-overlay-pane, [class*="modal"]').filter(
        has_text=INACTIVITY_RE
    ).filter(visible=True)
    expect(inactivity_modals).to_have_count(0)
    expect(page.locator('[data-qa-id="floating-signout-timer-cancel-btn"]')).to_be_hidden()
    assert re.sub(r"\s+", " ", class_button(page).inner_text()).strip() == baseline_class
    assert re.sub(r"\s+", " ", topic_button(page).inner_text()).strip() == baseline_topic
    assert _read_auth_snapshot_ok(page)
    if min_refreshes > 0:
        assert len(tracker["extend_ok"]) >= min_refreshes, f"Expected >= {min_refreshes} /sso/extend calls, got {len(tracker['extend_ok'])}"
        assert len(tracker["token_ok"]) >= min_refreshes, f"Expected >= {min_refreshes} /sso/token calls, got {len(tracker['token_ok'])}"


def _read_auth_snapshot_ok(page) -> bool:
    return bool(_read_auth_state_snapshot(page)["has_any_token"])


def _run_continuous_activity(page, stages: list[dict], cleanup):
    tracker = _track_session_network(page)
    sign_in_with_pin(page, get_credentials()["pin"])
    tracker["active"] = True
    cleanup(lambda: sign_out(page) if avatar(page).is_visible() else None)

    baseline_class = re.sub(r"\s+", " ", class_button(page).inner_text()).strip()
    baseline_topic = re.sub(r"\s+", " ", topic_button(page).inner_text()).strip()
    _assert_session_active(page, tracker, baseline_class, baseline_topic, min_refreshes=0)

    auth_start = time.time()
    tick = 0
    prev_extend = 0
    prev_token = 0
    for st in stages:
        end_ts = auth_start + st["end_min"] * 60
        while time.time() < end_ts:
            _perform_user_activity_tick(page, tick)
            tick += 1
            remaining = end_ts - time.time()
            if remaining > 0:
                page.wait_for_timeout(int(min(15.0, remaining) * 1000))
        _toggle_contents_and_verify(page)
        assert (time.time() - auth_start) >= st["end_min"] * 60
        _assert_session_active(page, tracker, baseline_class, baseline_topic, min_refreshes=st["min_refreshes"])
        if st.get("require_growth"):
            assert len(tracker["extend_ok"]) > prev_extend
            assert len(tracker["token_ok"]) > prev_token
        prev_extend = len(tracker["extend_ok"])
        prev_token = len(tracker["token_ok"])

    tracker["active"] = False
    sign_out(page)


def test_tm_auth_08_continuous_activity_5_minutes(guest_page, cleanup):
    _run_continuous_activity(
        guest_page,
        [{"end_min": 5, "min_refreshes": 1, "require_growth": False}],
        cleanup,
    )


def test_tm_auth_07_continuous_activity_10_minutes(guest_page, cleanup):
    _run_continuous_activity(
        guest_page,
        [{"end_min": 10, "min_refreshes": 2, "require_growth": False}],
        cleanup,
    )


def test_tm_auth_09_continuous_activity_15_minutes(guest_page, cleanup):
    _run_continuous_activity(
        guest_page,
        [
            {"end_min": 5, "min_refreshes": 1, "require_growth": False},
            {"end_min": 10, "min_refreshes": 2, "require_growth": True},
            {"end_min": 15, "min_refreshes": 3, "require_growth": True},
        ],
        cleanup,
    )
