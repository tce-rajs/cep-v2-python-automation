"""Module 5: Teach - Curriculum (8 tests)."""
import re
import time
import pytest
from playwright.sync_api import expect

from config.class_map import get_env_settings
from config.test_data import TEST_DATA
from pages.client_helper import (
    apply_class_map,
    chapter_items,
    class_button,
    ensure_playlist_visible,
    open_class_chooser,
    open_contents,
    select_class_by_ui,
    select_topic_by_index,
    settled_card_titles,
    topic_button,
    topic_items,
)

GEOGRAPHY_CHAPTERS = [
    "1. Geography as a Discipline",
    "2. The Origin and Evolution of the Earth",
    "3. Interior of the Earth",
    "4. Distribution of Oceans and Continents",
    "5. Minerals and Rocks",
    "6. Geomorphic Processes",
    "7. Landforms and their Evolution",
    "8. Composition and Structure of Atmosphere",
    "9. Solar Radiation, Heat Balance and Temperature",
    "10. Atmospheric Circulation and Weather Systems",
    "11. Water in the Atmosphere",
    "12. World Climate and Climate Change",
    "13. Water (Oceans)",
    "14. Movements of Ocean Water",
    "15. Life on the Earth",
    "16. Biodiversity and Conservation",
    "17. India - Location",
    "18. Structure and Physiography",
    "19. Drainage System",
    "20. Climate",
    "21. Natural Vegetation",
    "22. Soils",
    "23. Natural Hazards and Disasters",
    "24. Practical Work: Introduction to Maps",
    "25. Practical Work: Map Scale",
    "26. Practical Work: Latitude, Longitude and Time",
]


def _norm_topic_num(txt: str) -> tuple[int, ...] | None:
    m = re.match(r"^\s*(\d+(?:\.\d+)*)", txt or "")
    if not m:
        return None
    return tuple(int(p) for p in m.group(1).split("."))


def test_st_nav_01_class_chooser_subject_list_and_cancel(teacher):
    starting_class = re.sub(r"\s+", " ", class_button(teacher).inner_text()).strip()
    open_class_chooser(teacher)
    teacher.locator('[data-qa-id="common-select-grade-btn"]').filter(has_text=re.compile(r"^\s*Class 11\s*$", re.I)).first.click()
    teacher.locator('[data-qa-id="common-select-division-btn"]').filter(has_text=re.compile(r"^\s*(?:Division\s+)?A\s*$", re.I)).first.click()
    subj_btns = teacher.locator('[data-qa-id="common-select-subject-btn"]')
    subj_btns.first.wait_for(state="visible", timeout=10000)
    subjects = [re.sub(r"\s+", " ", s).strip() for s in subj_btns.all_inner_texts() if s.strip()]
    assert len(subjects) > 0
    assert subjects == sorted(subjects, key=str.casefold), f"Subjects not sorted: {subjects}"

    class_button(teacher).click(force=True)
    expect(teacher.get_by_role("tab", name="All My Classes")).to_be_hidden(timeout=5000)
    assert re.sub(r"\s+", " ", class_button(teacher).inner_text()).strip() == starting_class


def test_st_nav_02_switching_subject_loads_ordered_chapters(teacher):
    assert select_class_by_ui(teacher, "Class 11", "A", "Mathematics")
    expect(class_button(teacher)).to_contain_text(re.compile(r"Mathematics", re.I))
    assert select_class_by_ui(teacher, "Class 11", "A", "Geography")
    expect(class_button(teacher)).to_contain_text(re.compile(r"Geography", re.I))

    open_contents(teacher)
    deadline = time.time() + 15
    chapters = []
    while time.time() < deadline:
        chapters = [re.sub(r"\s+", " ", c).strip() for c in chapter_items(teacher).all_inner_texts() if c.strip()]
        if len(chapters) >= len(GEOGRAPHY_CHAPTERS):
            break
        teacher.wait_for_timeout(300)
    assert chapters == GEOGRAPHY_CHAPTERS
    topic_button(teacher).click(force=True)
    expect(teacher.locator('[data-qa-id="playlist-chapter-tp-popup"]')).to_be_hidden(timeout=5000)


def test_smk_nav_03_recent_classes_switches_back(teacher):
    assert select_class_by_ui(teacher, "Class 9", "A", "Science")
    assert select_class_by_ui(teacher, "Class 11", "A", "Mathematics")

    open_class_chooser(teacher)
    teacher.get_by_role("tab", name="Recent Classes").click()
    recent_9 = teacher.locator('[data-qa-id="playlist-recently-selected-class-btn"]').filter(
        has_text=re.compile(r"Class\s*9.*Science", re.I)
    ).first
    expect(recent_9).to_be_visible(timeout=10000)
    recent_9.click()
    expect(class_button(teacher)).to_contain_text(re.compile(r"Class\s*9.*Science", re.I), timeout=15000)

    open_class_chooser(teacher)
    teacher.get_by_role("tab", name="Recent Classes").click()
    recent_11 = teacher.locator('[data-qa-id="playlist-recently-selected-class-btn"]').filter(
        has_text=re.compile(r"Class\s*11.*Mathematics", re.I)
    ).first
    expect(recent_11).to_be_visible(timeout=10000)
    recent_11.click()
    expect(class_button(teacher)).to_contain_text(re.compile(r"Class\s*11.*Mathematics", re.I), timeout=15000)


def test_smk_nav_04_next_previous_topic_navigation(teacher):
    assert select_class_by_ui(teacher, "Class 11", "A", "Mathematics")
    open_contents(teacher)
    chapter_items(teacher).first.click()
    topic_items(teacher).first.wait_for(state="visible", timeout=10000)
    count = topic_items(teacher).count()
    assert count > 1

    nums = []
    for i in range(count):
        open_contents(teacher)
        chapter_items(teacher).first.click()
        tp = topic_items(teacher).nth(i)
        tp.scroll_into_view_if_needed()
        expected_txt = re.sub(r"\s+", " ", tp.inner_text()).strip()
        tp.click()
        expect(topic_button(teacher)).to_have_text(re.compile(re.escape(expected_txt.split("|")[0].strip())), timeout=10000)
        parsed = _norm_topic_num(expected_txt)
        assert parsed is not None, f"Topic missing leading number: {expected_txt!r}"
        nums.append(parsed)
    assert nums == sorted(nums), f"Topics not in numeric order: {nums}"


def test_smk_nav_06_topic_search_filters_and_clears(teacher):
    search_cfg = get_env_settings()["curriculum_search"]
    assert select_class_by_ui(teacher, search_cfg["grade"], search_cfg["division"], search_cfg["subject"])
    open_contents(teacher)
    initial_chapters = chapter_items(teacher).count()
    assert initial_chapters > 0
    search_box = teacher.locator('[data-qa-id="playlist-chapter-tp-popup"] input').first
    expect(search_box).to_be_visible(timeout=5000)
    search_box.fill(search_cfg["term"])
    matched = topic_items(teacher).filter(has_text=re.compile(search_cfg["match_pattern"], re.I)).first
    expect(matched).to_be_visible(timeout=10000)
    search_box.fill("")
    expect(chapter_items(teacher)).to_have_count(initial_chapters, timeout=10000)
    topic_button(teacher).click(force=True)
    expect(teacher.locator('[data-qa-id="playlist-chapter-tp-popup"]')).to_be_hidden(timeout=5000)


def test_st_nav_03_single_topic_displays_chapter_and_topics(teacher):
    assert select_class_by_ui(teacher, "Class 12", "A", "Physics")
    assert select_topic_by_index(teacher, 0, 0)
    ensure_playlist_visible(teacher)
    cards_11 = settled_card_titles(teacher)
    assert len(cards_11) > 0

    assert select_topic_by_index(teacher, 0, 1)
    expect(topic_button(teacher)).to_contain_text(re.compile(r"^\s*1\.2\b"))
    cards_12 = settled_card_titles(teacher)
    assert len(cards_12) > 0
    assert cards_12 != cards_11

    assert select_topic_by_index(teacher, 0, 0)
    expect(topic_button(teacher)).to_contain_text(re.compile(r"^\s*1\.1\b"))
    assert settled_card_titles(teacher) == cards_11


@pytest.mark.xfail(reason="Known Defect (TM-NAV-01): Contents search shows blank popup instead of 'Result Not Found'.")
def test_tm_nav_01_empty_topic_search_shows_not_found(teacher):
    open_contents(teacher)
    popup = teacher.locator('[data-qa-id="playlist-chapter-tp-popup"]')
    search_box = popup.locator("input").first
    expect(search_box).to_be_visible(timeout=5000)
    search_box.fill(TEST_DATA["no_match_search"])
    expect(topic_items(teacher)).to_have_count(0, timeout=5000)
    expect(popup).to_contain_text(re.compile(r"result\s+not\s+found", re.I), timeout=5000)


def test_tm_nav_02_closing_class_chooser_and_playlist_options(teacher):
    apply_class_map(teacher, "scratchBoard")
    active_before = re.sub(r"\s+", " ", topic_button(teacher).inner_text()).strip()
    open_class_chooser(teacher)
    teacher.keyboard.press("Escape")
    if teacher.get_by_role("tab", name="All My Classes").is_visible():
        class_button(teacher).click(force=True)
    expect(teacher.get_by_role("tab", name="All My Classes")).to_be_hidden(timeout=5000)
    assert re.sub(r"\s+", " ", topic_button(teacher).inner_text()).strip() == active_before

    ensure_playlist_visible(teacher)
    opts = teacher.locator('[data-qa-id="playlist-filter-menu-select"]')
    teacher.locator('[data-qa-id="playlist-resource-nav-filter-menu"]').click(force=True)
    opts.first.wait_for(state="visible", timeout=5000)
    teacher.locator('[data-qa-id="playlist-resource-nav-filter-menu"]').click(force=True)
    expect(opts.first).to_be_hidden(timeout=5000)
    assert re.sub(r"\s+", " ", topic_button(teacher).inner_text()).strip() == active_before
