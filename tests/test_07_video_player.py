"""Module 7: Teach - Video Player (7 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_name
from pages.client_helper import (
    apply_class_map,
    close_players,
    ensure_playlist_visible,
    select_topic_by_index,
    svg_board,
    topic_button,
)


def _video_card(page):
    return page.locator('[data-qa-id="playlist-resource-card"]:has(img.type-icon[src*="ic.AVMediaVideo" i])').first


def _find_video_frame(page, timeout_sec: float = 25.0):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        for fr in page.frames:
            try:
                if fr.locator("video#pageVideo, video").count() > 0:
                    return fr
            except Exception:
                pass
        page.wait_for_timeout(300)
    raise AssertionError("Video player frame with <video> not found")


def _video_state(frame) -> dict:
    return frame.locator("video#pageVideo, video").first.evaluate(
        """v => ({
            ready: v.readyState,
            paused: v.paused,
            time: v.currentTime,
            duration: v.duration || 0,
            muted: v.muted,
            volume: v.volume,
            width: v.getBoundingClientRect().width
        })"""
    )


def _open_video_player(page, cleanup):
    cleanup(lambda: close_players(page))
    ensure_playlist_visible(page)
    card = _video_card(page)
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    frame = _find_video_frame(page)
    deadline = time.time() + 25
    while time.time() < deadline:
        st = _video_state(frame)
        if st["ready"] >= 2:
            return frame
        page.wait_for_timeout(300)
    assert _video_state(frame)["ready"] >= 2, "Video did not reach readyState >= 2"
    return frame


def _play_video(frame):
    frame.locator("#nav-playButton").click(force=True)
    deadline = time.time() + 10
    while time.time() < deadline:
        if not _video_state(frame)["paused"]:
            return
        frame.page.wait_for_timeout(200)
    assert not _video_state(frame)["paused"], "Video remained paused after clicking #nav-playButton"


def _elapsed_delta(frame, ms: int = 1800) -> float:
    t1 = _video_state(frame)["time"]
    frame.page.wait_for_timeout(ms)
    t2 = _video_state(frame)["time"]
    return t2 - t1


def _expect_no_active_video(page, timeout_sec: float = 10.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        playing = False
        for fr in page.frames:
            try:
                v = fr.locator("video#pageVideo, video").first
                if v.count() > 0 and not v.evaluate("el => el.paused"):
                    playing = True
                    break
            except Exception:
                pass
        if not playing:
            return
        page.wait_for_timeout(250)
    raise AssertionError("Video is still playing after closing or switching topics")


@pytest.mark.class_map("playlistGeneral")
def test_st_vid_01_video_opens_and_plays(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    st = _video_state(frame)
    assert st["width"] > 0 and st["duration"] > 0
    _play_video(frame)
    assert _elapsed_delta(frame, 1800) > 0.5


@pytest.mark.class_map("playlistGeneral")
def test_st_vid_02_video_pause_and_resume(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    frame.locator("#nav-pauseButton").click(force=True)
    deadline = time.time() + 10
    while time.time() < deadline:
        if _video_state(frame)["paused"]:
            break
        teacher.wait_for_timeout(200)
    assert _video_state(frame)["paused"]
    assert _elapsed_delta(frame, 2000) < 0.05


@pytest.mark.class_map("playlistGeneral")
def test_st_vid_03_paused_video_resumes_from_paused_time(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    deadline = time.time() + 20
    while time.time() < deadline:
        if _video_state(frame)["time"] >= 8:
            break
        teacher.wait_for_timeout(300)
    assert _video_state(frame)["time"] >= 8

    frame.locator("#nav-pauseButton").click(force=True)
    paused_at = _video_state(frame)["time"]
    assert _video_state(frame)["paused"]

    _play_video(frame)
    resumed_at = _video_state(frame)["time"]
    assert resumed_at >= paused_at - 0.5
    assert _elapsed_delta(frame, 1500) > 0.5


@pytest.mark.class_map("playlistGeneral")
def test_st_vid_04_seek_video_via_progress_bar(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    slider = frame.locator("#nav-slider")
    box = slider.bounding_box()
    assert box is not None
    teacher.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] / 2)
    deadline = time.time() + 10
    while time.time() < deadline:
        st = _video_state(frame)
        if st["duration"] > 0 and abs(st["time"] / st["duration"] - 0.5) < 0.1:
            return
        teacher.wait_for_timeout(250)
    st = _video_state(frame)
    assert abs(st["time"] / st["duration"] - 0.5) < 0.1


@pytest.mark.class_map("playlistGeneral")
def test_smk_vid_04_video_audio_mute_and_unmute(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    mute_btn = frame.locator("#myMuteIcon")
    if _video_state(frame)["muted"]:
        mute_btn.click(force=True)
        assert not _video_state(frame)["muted"]
    mute_btn.click(force=True)
    assert _video_state(frame)["muted"]
    mute_btn.click(force=True)
    st = _video_state(frame)
    assert not st["muted"] and st["volume"] > 0


@pytest.mark.class_map("playlistGeneral")
def test_st_vid_05_closing_video_stops_audio(teacher, cleanup):
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)
    _expect_no_active_video(teacher)


@pytest.mark.class_map("playlistGeneral")
def test_tm_neg_02_switching_topics_stops_active_video(teacher, cleanup):
    cleanup(lambda: apply_class_map(teacher, "playlistGeneral"))
    frame = _open_video_player(teacher, cleanup)
    _play_video(frame)
    target_idx = 0 if get_env_name() == "ultra" else 1
    assert select_topic_by_index(teacher, 0, target_idx)
    expect(topic_button(teacher)).to_contain_text(re.compile(r"1\.(1|2)\b"))
    expect(teacher.locator("app-video-player .player").filter(visible=True)).to_have_count(0, timeout=10000)
    _expect_no_active_video(teacher)
