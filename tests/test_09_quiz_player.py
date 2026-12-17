"""Module 9: Teach - Quiz Player (8 tests)."""
import re
import pytest
from playwright.sync_api import expect

from pages.client_helper import close_players, ensure_playlist_visible, svg_board


def _open_quiz(page, cleanup):
    cleanup(lambda: close_players(page))
    ensure_playlist_visible(page)
    card = page.locator('[data-qa-id="playlist-quiz-card"]').filter(visible=True).first
    expect(card).to_be_visible(timeout=15000)
    card.dblclick(force=True)
    dialog = page.locator(".quiz-player, mat-dialog-container").filter(visible=True).last
    expect(dialog).to_be_visible(timeout=15000)
    return dialog


def _quiz_numbers(page):
    return page.locator("li.page-item.number-item")


def _quiz_current(page) -> str:
    return re.sub(r"\s+", "", page.locator("li.page-item.number-item.active").first.inner_text())


def _quiz_submit(page):
    return page.get_by_role("button", name=re.compile(r"submit", re.I)).filter(visible=True).first


def _quiz_next(page):
    return page.locator("li.page-item.next-item button, button:has-text('Next')").filter(visible=True).first


def _answer_current(page):
    opt = page.locator(".quiz-option, .option-item, mat-radio-button, input[type='radio']").filter(visible=True).first
    expect(opt).to_be_visible(timeout=10000)
    opt.click(force=True)
    _quiz_submit(page).click(force=True)


@pytest.mark.class_map("quizTopic")
def test_st_quiz_01_quiz_opens_on_question_1(teacher, cleanup):
    _open_quiz(teacher, cleanup)
    expect(_quiz_numbers(teacher)).to_have_count(4)
    assert _quiz_current(teacher) == "1"
    q_txt = teacher.locator(".quiz-question, .question-text").filter(visible=True).first.inner_text().strip()
    assert q_txt != ""


@pytest.mark.skip(reason="BLOCKED (ST-QUIZ-02): C-1 correct options for Q1-Q4 pending content sign-off.")
@pytest.mark.class_map("quizTopic")
def test_st_quiz_02_select_answer_and_submit():
    pass


@pytest.mark.skip(reason="BLOCKED (ST-QUIZ-03): C-1 known incorrect/correct options pending content sign-off.")
@pytest.mark.class_map("quizTopic")
def test_st_quiz_03_question_navigator_jump():
    pass


@pytest.mark.class_map("quizTopic")
def test_smk_quiz_03_submitted_answer_persists_across_nav(teacher, cleanup):
    _open_quiz(teacher, cleanup)
    _answer_current(teacher)
    _quiz_next(teacher).click(force=True)
    expect(teacher.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*2\s*$"), timeout=10000)
    _quiz_numbers(teacher).nth(0).locator("button").click(force=True)
    expect(teacher.locator("li.page-item.number-item.active")).to_have_text(re.compile(r"^\s*1\s*$"), timeout=10000)
    expect(teacher.locator("li.page-item.number-item button.correct, .quiz-option.correct")).to_have_count(1)
    expect(_quiz_submit(teacher)).to_be_hidden()


@pytest.mark.class_map("quizTopic")
def test_st_quiz_04_completing_all_questions_shows_summary(teacher, cleanup):
    _open_quiz(teacher, cleanup)
    for i in range(1, 5):
        assert _quiz_current(teacher) == str(i)
        _answer_current(teacher)
        if i < 4:
            _quiz_next(teacher).click(force=True)
    expect(teacher.get_by_text(re.compile(r"summary|completed|score|result", re.I)).filter(visible=True).first).to_be_visible(timeout=10000)
    marked = teacher.locator("li.page-item.number-item button.correct, li.page-item.number-item button.incorrect").count()
    assert marked == 4


@pytest.mark.class_map("quizTopic")
def test_st_quiz_05_closing_and_reopening_quiz(teacher, cleanup):
    _open_quiz(teacher, cleanup)
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)
    _open_quiz(teacher, cleanup)
    assert _quiz_current(teacher) == "1"


@pytest.mark.class_map("quizTopic")
def test_tm_quiz_06_quiz_skip_and_show_answer(teacher, cleanup):
    _open_quiz(teacher, cleanup)
    expect(_quiz_submit(teacher)).to_be_disabled()
    show_ans = teacher.get_by_text(re.compile(r"show answer", re.I)).filter(visible=True).first
    expect(show_ans).to_be_visible(timeout=10000)
    show_ans.click(force=True)
    expect(teacher.locator(".correct").filter(visible=True).first).to_be_visible(timeout=10000)
    expect(_quiz_next(teacher)).to_be_visible()
    close_players(teacher)
    expect(svg_board(teacher)).to_be_visible(timeout=10000)


@pytest.mark.skip(reason="BLOCKED: Content location for an image-based quiz is not configured.")
def test_tm_quiz_07_image_question_quiz():
    pass
