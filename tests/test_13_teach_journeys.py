"""Module 13: Teach - End-to-End Journeys (2 tests)."""
import re
import time
from playwright.sync_api import expect

from config.test_data import get_credentials
from pages.client_helper import (
    apply_class_map,
    avatar,
    close_players,
    delete_path,
    draw_stroke,
    ensure_playlist_visible,
    expect_guest_mode,
    sign_in_with_pin,
    sign_out,
    svg_board,
    wait_for_board_save,
    wait_for_board_to_settle,
)
from utils.app_launcher import launch_electron_client


def test_st_jrn_01_end_to_end_lesson_flow(pw, request):
    creds = get_credentials()
    stroke_d = None
    with launch_electron_client(pw) as c1:
        p1 = c1.page
        request.node._active_page = p1
        sign_in_with_pin(p1, creds["pin"])
        wait_for_board_to_settle(p1)
        apply_class_map(p1, "quizTopic")
        ensure_playlist_visible(p1)

        vid_card = p1.locator('[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="ic.AVMediaVideo" i])').first
        expect(vid_card).to_be_visible(timeout=15000)
        vid_card.dblclick(force=True)
        vframe = next((fr for fr in p1.frames if fr.locator("video#pageVideo, video").count() > 0), None)
        deadline = time.time() + 20
        while vframe is None and time.time() < deadline:
            p1.wait_for_timeout(300)
            vframe = next((fr for fr in p1.frames if fr.locator("video#pageVideo, video").count() > 0), None)
        assert vframe is not None
        vframe.locator("#nav-playButton").click(force=True)
        p1.wait_for_timeout(3000)
        assert vframe.locator("video#pageVideo, video").first.evaluate("v => v.currentTime") > 1
        close_players(p1)

        ws_card = p1.locator('[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="ic.Worksheet" i])').filter(
            has_text=re.compile(r"^\s*Arguments and Parameters\s*$", re.I)
        ).first
        expect(ws_card).to_be_visible(timeout=15000)
        ws_card.dblclick(force=True)
        p1.locator("li.page-item.next-item button").click(force=True)
        expect(p1.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*2\s*$"), timeout=10000)
        close_players(p1)

        apply_class_map(p1, "scratchBoard")
        stroke = draw_stroke(p1, (340, 300), (520, 360))
        stroke_d = stroke.get_attribute("d")
        wait_for_board_save(p1)

    with launch_electron_client(pw) as c2:
        p2 = c2.page
        request.node._active_page = p2
        sign_in_with_pin(p2, creds["pin"])
        wait_for_board_to_settle(p2)
        apply_class_map(p2, "scratchBoard")
        persisted = svg_board(p2).locator(f'path[d="{stroke_d}"]')
        expect(persisted).to_have_count(1, timeout=30000)
        delete_path(p2, persisted)
        wait_for_board_save(p2)
        sign_out(p2)
        expect_guest_mode(p2)


def test_smk_jrn_04_multi_topic_lesson_continuity(guest_page, cleanup):
    """SMK-JRN-04: Guest and Teacher Whiteboards Stay Isolated."""
    expect_guest_mode(guest_page)
    guest_stroke = draw_stroke(guest_page, (330, 300), (560, 350))
    guest_d = guest_stroke.get_attribute("d")
    cleanup(lambda: sign_out(guest_page) if avatar(guest_page).is_visible() else None)

    sign_in_with_pin(guest_page, get_credentials()["pin"])
    wait_for_board_to_settle(guest_page)
    expect(svg_board(guest_page).locator(f'path[d="{guest_d}"]')).to_have_count(0)

    sign_out(guest_page)
    expect_guest_mode(guest_page)
    expect(svg_board(guest_page).locator(f'path[d="{guest_d}"]')).to_have_count(0)
