"""Beginner-friendly shared UI helpers for CEP v2 Python Playwright tests."""
import re
from playwright.sync_api import Error as PlaywrightError, Locator, Page, TimeoutError as PlaywrightTimeoutError, expect

from config.class_map import get_class_map, get_env_settings


# --- Common Locators ---
def avatar(page: Page) -> Locator:
    return page.locator('[data-qa-id="toolbar-user-avatar"]')


def guest_banner(page: Page) -> Locator:
    return page.get_by_text("You are currently in Guest Mode.")


def sign_in_toggle(page: Page) -> Locator:
    return page.locator('[data-qa-id="login-auth-toggle-button"]')


def pin_box(page: Page, index: int) -> Locator:
    return page.locator(f'[data-qa-id="login-pin-digit-input-{index}"]')


def pin_error(page: Page) -> Locator:
    return page.locator('[data-qa-id="login-pin-error-message"]')


def class_button(page: Page) -> Locator:
    return page.locator('[data-qa-id="playlist-current-grade-subject-btn"]')


def topic_button(page: Page) -> Locator:
    return page.locator('[data-qa-id="playlist-chapter-topic-btn"]')


def svg_board(page: Page) -> Locator:
    return page.locator('[data-qa-id="wb-drawing-container"] svg').first


def board_paths(page: Page) -> Locator:
    return svg_board(page).locator("path")


def board_texts(page: Page) -> Locator:
    return svg_board(page).locator("foreignObject.text-element")


# --- Click / Visual Helpers ---
def visual_box(locator: Locator) -> dict:
    return locator.evaluate("""(el) => {
        const r = el.getBoundingClientRect();
        const panel = el.closest('.float-ui-container');
        const inner = panel && panel.querySelector('.ngxp__inner');
        if (panel && inner) {
            const pr = panel.getBoundingClientRect();
            const ir = inner.getBoundingClientRect();
            if (ir.width > 0 && ir.height > 0 && (Math.abs(pr.width - ir.width) > 2 || Math.abs(pr.left - ir.left) > 2)) {
                const sx = pr.width / ir.width;
                const sy = pr.height / ir.height;
                return { x: pr.left + (r.left - ir.left) * sx, y: pr.top + (r.top - ir.top) * sy, width: r.width * sx, height: r.height * sy };
            }
        }
        return { x: r.left, y: r.top, width: r.width, height: r.height };
    }""")


def click_visual(page: Page, locator: Locator) -> None:
    try:
        locator.scroll_into_view_if_needed()
    except PlaywrightError:
        pass
    box = visual_box(locator)
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def _click_until_visible(trigger: Locator, target: Locator, attempts: int = 2, timeout_ms: int = 5000) -> None:
    for _ in range(attempts):
        if target.is_visible():
            return
        trigger.click(force=True)
        try:
            target.wait_for(state="visible", timeout=timeout_ms)
            return
        except PlaywrightTimeoutError:
            pass
    expect(target).to_be_visible(timeout=max(timeout_ms, 10000))


# --- Guest / Auth / Mode Switch ---
def expect_guest_mode(page: Page) -> None:
    expect(guest_banner(page)).to_be_visible(timeout=20000)
    expect(sign_in_toggle(page)).to_be_visible()
    expect(avatar(page)).to_be_hidden()


def open_pin_screen(page: Page) -> None:
    expect(sign_in_toggle(page)).to_be_visible(timeout=20000)
    expect(avatar(page)).to_be_hidden()
    modal = page.locator('[data-qa-id="login-auth-modal-container"]')
    cls = modal.get_attribute("class") or ""
    if "login-modal-outer--active" not in cls:
        sign_in_toggle(page).click()
    expect(pin_box(page, 0)).to_be_visible(timeout=10000)


def type_pin(page: Page, digits: str) -> None:
    for _ in range(3):
        if pin_error(page).count() > 0 or avatar(page).is_visible():
            return
        for i, digit in enumerate(str(digits)):
            box = pin_box(page, i)
            if not box.is_visible():
                break
            if box.input_value() == "":
                box.fill(digit)
        page.wait_for_timeout(1500)


def sign_in_with_pin(page: Page, pin: str) -> None:
    if avatar(page).is_visible():
        sign_out(page)
    open_pin_screen(page)
    type_pin(page, pin)
    if pin_error(page).count() > 0 and not avatar(page).is_visible():
        msg = (pin_error(page).text_content() or "").strip()
        raise AssertionError(f"Teacher PIN sign-in failed: {msg}")
    expect(avatar(page)).to_be_visible(timeout=20000)


def sign_in_with_password(page: Page, school_search: str, school: str, username: str, password: str) -> None:
    open_pin_screen(page)
    page.locator('[data-qa-id="login-pin-password-link"]').click()
    page.locator('[data-qa-id="login-pwd-school-select"]').click()
    page.keyboard.type(school_search or school, delay=40)
    option = page.locator(".ng-option").filter(has_text=re.compile(re.escape(school), re.I)).first
    expect(option).to_be_visible(timeout=15000)
    option.click()
    page.locator('[data-qa-id="login-pwd-username-input"]').fill(username)
    page.locator('[data-qa-id="login-pwd-password-input"]').fill(password)
    page.locator('[data-qa-id="login-pwd-submit-button"]').click()
    expect(avatar(page)).to_be_visible(timeout=30000)


def open_user_menu(page: Page) -> None:
    sign_out_btn = page.locator('[data-qa-id="toolbar-profile-signout-btn"]')
    _click_until_visible(avatar(page), sign_out_btn, attempts=2, timeout_ms=5000)


def sign_out(page: Page) -> None:
    try:
        page.keyboard.press("Escape")
    except PlaywrightError:
        pass
    open_user_menu(page)
    click_visual(page, page.locator('[data-qa-id="toolbar-profile-signout-btn"]'))
    expect_guest_mode(page)


def switch_to_plan_mode(page: Page) -> None:
    open_user_menu(page)
    planning = page.get_by_text("Planning", exact=True).filter(visible=True).last
    click_visual(page, planning)
    expect(page).to_have_url(re.compile(r"/plan/"), timeout=30000)


def switch_to_teach_mode(page: Page) -> None:
    trigger = page.locator("nav .header-right .userNameText").filter(visible=True).last
    teaching = page.get_by_text("Teaching", exact=True).filter(visible=True).last
    expect(trigger).to_be_visible(timeout=15000)
    _click_until_visible(trigger, teaching, attempts=2, timeout_ms=5000)
    teaching.click()
    expect(page).to_have_url(re.compile(r"/teach/"), timeout=30000)
    expect(avatar(page)).to_be_visible(timeout=30000)


# --- Whiteboard Helpers ---
def wait_for_board_to_settle(page: Page, attempts: int = 10) -> None:
    svg = svg_board(page)
    svg.wait_for(state="visible", timeout=20000)
    last = -1
    stable = 0
    for _ in range(attempts):
        current = svg.locator("path, foreignObject").count()
        stable = stable + 1 if current == last else 0
        last = current
        if stable >= 2:
            return
        page.wait_for_timeout(450)


def wait_for_board_save(page: Page, timeout: int = 45000) -> None:
    expect(page.locator(".wb-save-status.wb-save-saved").first).to_be_attached(timeout=timeout)
    if get_env_settings().get("supports_saved_header_badge", True):
        expect(page.get_by_text("Saved", exact=True).first).to_be_visible(timeout=min(timeout, 20000))


def activate_tool(page: Page, tool_id: str) -> None:
    tool = page.locator(f'[data-qa-id="toolbar-tool-{tool_id}"]')
    active = tool.locator(".toolpadding.changecolor")
    if active.count() == 0:
        tool.click(force=True)
        expect(active).to_have_count(1, timeout=5000)


def open_tool_panel(page: Page, tool_id: str) -> Locator:
    tool = page.locator(f'[data-qa-id="toolbar-tool-{tool_id}"]')
    panel = page.locator(".toolbar-submenu-floating-ui .float-ui-container:visible")
    contents = {
        "gtBackground": '[data-qa-id^="toolbar-background-"]',
        "gtErase": '[data-qa-id="toolbar-eraser-free-toggle"]',
        "gtMagnet": '[data-qa-id^="toolbar-magnet-"]',
        "gtPen": ".penColorOption",
        "gtShapes": '[data-qa-id^="toolbar-shape-"]',
        "gtWidgets": '[data-qa-id^="toolbar-widget-tool-"]',
        "gtZoom": '[data-qa-id="toolbar-zoom-minimap-btn"]',
    }
    content = panel.locator(contents[tool_id]).first
    if content.is_visible():
        return panel
    tool.dblclick(force=True)
    try:
        content.wait_for(state="visible", timeout=2500)
    except PlaywrightTimeoutError:
        tool.dblclick(force=True)
        expect(content).to_be_visible(timeout=10000)
    return panel


def stable_path(page: Page, path_locator: Locator) -> Locator:
    """Wait for a just-drawn SVG path's 'd' attribute to stabilize and disambiguate duplicates by id."""
    d = path_locator.get_attribute("d")
    for _ in range(10):
        page.wait_for_timeout(150)
        nxt = path_locator.get_attribute("d")
        if nxt == d:
            break
        d = nxt
    assert d, "Created whiteboard path has no path data"
    by_data = svg_board(page).locator(f'path[d="{d}"]')
    if by_data.count() <= 1:
        return by_data
    elem_id = path_locator.get_attribute("id")
    assert elem_id, "Created whiteboard path duplicates an existing path and has no id"
    return svg_board(page).locator(f'path[id="{elem_id}"]')


def draw_stroke(page: Page, start=(350, 300), end=(520, 370)) -> Locator:
    before = board_paths(page).count()
    activate_tool(page, "gtPen")
    box = svg_board(page).bounding_box()
    assert box is not None, "Whiteboard SVG has no bounding box"

    def _drag():
        page.mouse.move(box["x"] + start[0], box["y"] + start[1])
        page.mouse.down()
        for step in range(1, 15):
            t = step / 14
            page.mouse.move(
                box["x"] + start[0] + (end[0] - start[0]) * t,
                box["y"] + start[1] + (end[1] - start[1]) * t,
            )
        page.mouse.up()

    _drag()
    try:
        expect(board_paths(page)).not_to_have_count(before, timeout=2500)
    except AssertionError:
        _drag()
        expect(board_paths(page)).not_to_have_count(before, timeout=5000)
    return stable_path(page, board_paths(page).last)


def add_text_box(page: Page, text: str = "Sample Note", x: int = 420, y: int = 280) -> Locator:
    before = board_texts(page).count()
    activate_tool(page, "gtInserttext")
    box = svg_board(page).bounding_box()
    assert box is not None
    page.mouse.click(box["x"] + x, box["y"] + y)
    expect(board_texts(page)).not_to_have_count(before, timeout=5000)
    text_box = board_texts(page).last
    editor = text_box.locator('.text-input-container[contenteditable="true"]')
    expect(editor).to_be_visible(timeout=5000)
    editor.fill(text)
    page.locator('[data-qa-id="toolbar-tool-gtSelect"]').click(force=True)
    expect(text_box).to_contain_text(text)
    return text_box


# --- Curriculum / Class Map Helpers ---
def _norm(val: str) -> str:
    return re.sub(r"\s+", " ", val or "").strip().lower()


def _norm_class(val: str) -> str:
    s = _norm(val)
    s = re.sub(r"\s+expand_more$", "", s)
    s = re.sub(r"\b(class\s+\d+)\s*\|\s*([a-z])\s*\|", r"\1\2 |", s, flags=re.I)
    return s


def open_class_chooser(page: Page, tries: int = 4) -> None:
    all_tab = page.get_by_role("tab", name="All My Classes")
    for attempt in range(tries):
        if all_tab.is_visible():
            return
        class_button(page).click(force=True, timeout=10000)
        try:
            all_tab.wait_for(state="visible", timeout=4000 + attempt * 2000)
            return
        except PlaywrightTimeoutError:
            pass
    expect(all_tab).to_be_visible(timeout=5000)


def close_class_chooser(page: Page) -> None:
    all_tab = page.get_by_role("tab", name="All My Classes")
    if not all_tab.is_visible():
        return
    current = _norm_class(class_button(page).inner_text())
    page.get_by_role("tab", name="Recent Classes").click()
    entries = page.locator('[data-qa-id="playlist-recently-selected-class-btn"]')
    for i in range(entries.count()):
        cand = _norm_class(entries.nth(i).inner_text())
        if cand and (cand == current or current in cand):
            entries.nth(i).click()
            all_tab.wait_for(state="hidden", timeout=5000)
            return
    class_button(page).click(force=True)


def select_class_by_ui(page: Page, grade_label: str, division_label: str, subject_label: str) -> bool:
    cur = _norm_class(class_button(page).inner_text()).replace(" ", "")
    expected = f"{grade_label}{division_label or ''}|{subject_label}".replace(" ", "").lower()
    if expected in cur:
        return True

    open_class_chooser(page)
    all_tab = page.get_by_role("tab", name="All My Classes")
    all_tab.click()
    grade_btns = page.locator('[data-qa-id="common-select-grade-btn"]')
    grade_btns.first.wait_for(state="visible", timeout=10000)
    grade = grade_btns.filter(has_text=re.compile(rf"^\s*{re.escape(grade_label)}\s*$", re.I)).first
    if not grade.is_visible():
        close_class_chooser(page)
        return False
    grade.click()

    div_btns = page.locator('[data-qa-id="common-select-division-btn"]')
    div_btns.first.wait_for(state="visible", timeout=10000)
    div = div_btns.filter(has_text=re.compile(rf"^\s*(?:Division\s+)?{re.escape(division_label)}\s*$", re.I)).first
    if not div.is_visible():
        close_class_chooser(page)
        return False
    div.click()

    subj_btns = page.locator('[data-qa-id="common-select-subject-btn"]')
    subj_btns.first.wait_for(state="visible", timeout=10000)
    subj = subj_btns.filter(has_text=re.compile(rf"^\s*{re.escape(subject_label)}\s*$", re.I)).first
    if not subj.is_visible():
        close_class_chooser(page)
        return False
    subj.click()
    all_tab.wait_for(state="hidden", timeout=10000)
    expect(class_button(page)).to_contain_text(re.compile(re.escape(grade_label), re.I), timeout=20000)
    return True


def _norm_topic_label(val: str) -> str:
    s = _norm(val)
    m = re.match(r"^(\d+(?:\.\d+)?)\b", s)
    return m.group(1) if m else s


def _open_contents_popup(page: Page) -> Locator:
    popup = page.locator('[data-qa-id="playlist-chapter-tp-popup"]')
    if not popup.is_visible():
        topic_button(page).click(force=True)
        popup.wait_for(state="visible", timeout=10000)
    return popup


def _close_contents_popup(page: Page) -> None:
    popup = page.locator('[data-qa-id="playlist-chapter-tp-popup"]')
    if popup.is_visible():
        topic_button(page).click(force=True)
        try:
            popup.wait_for(state="hidden", timeout=5000)
        except PlaywrightTimeoutError:
            pass


def chapter_items(page: Page) -> Locator:
    return page.locator('[data-qa-id="playlist-select-chapter"]')


def topic_items(page: Page) -> Locator:
    return page.locator('[data-qa-id="playlist-select-topic"]')


def open_contents(page: Page) -> Locator:
    return _open_contents_popup(page)


def select_topic_by_index(page: Page, chapter_index: int = 0, topic_index: int = 0) -> str | None:
    _open_contents_popup(page)

    chapters = page.locator('[data-qa-id="playlist-select-chapter"]')
    topics = page.locator('[data-qa-id="playlist-select-topic"]')
    ch = chapters.nth(chapter_index)
    if not ch.is_visible():
        return None
    ch.click()
    try:
        topics.first.wait_for(state="visible", timeout=3000)
    except PlaywrightTimeoutError:
        if topic_index == 0:
            _close_contents_popup(page)
            return topic_button(page).inner_text().strip()
        return None

    tp = topics.nth(topic_index)
    if not tp.is_visible():
        return None
    tp.scroll_into_view_if_needed()
    label = tp.inner_text().strip()
    tp.click()
    _close_contents_popup(page)
    return label


def select_topic_by_label(page: Page, target_label: str) -> str | None:
    target_norm = _norm(target_label)
    target_num = _norm_topic_label(target_label)
    if not target_norm:
        return None
    current_txt = topic_button(page).inner_text().strip()
    if _norm(current_txt) == target_norm or _norm_topic_label(current_txt) == target_num:
        return current_txt

    _open_contents_popup(page)
    chapters = page.locator('[data-qa-id="playlist-select-chapter"]')
    topics = page.locator('[data-qa-id="playlist-select-topic"]')
    ch_count = chapters.count()
    for ch_idx in range(ch_count):
        _open_contents_popup(page)
        ch = chapters.nth(ch_idx)
        if not ch.is_visible():
            break
        ch.click()
        try:
            topics.first.wait_for(state="visible", timeout=3000)
        except PlaywrightTimeoutError:
            continue
        tp_count = topics.count()
        for tp_idx in range(tp_count):
            item = topics.nth(tp_idx)
            raw_txt = item.inner_text().strip()
            if _norm(raw_txt) == target_norm or _norm_topic_label(raw_txt) == target_num:
                item.scroll_into_view_if_needed()
                item.click()
                _close_contents_popup(page)
                return raw_txt
    _close_contents_popup(page)
    return None


def select_topic_by_title(page: Page, target_title: str) -> str | None:
    target_norm = _norm(target_title)
    if not target_norm:
        return None
    current_txt = topic_button(page).inner_text().strip()
    if target_norm in _norm(current_txt):
        return current_txt

    _open_contents_popup(page)
    chapters = page.locator('[data-qa-id="playlist-select-chapter"]')
    topics = page.locator('[data-qa-id="playlist-select-topic"]')
    ch_count = chapters.count()
    for ch_idx in range(ch_count):
        _open_contents_popup(page)
        ch = chapters.nth(ch_idx)
        if not ch.is_visible():
            break
        ch.click()
        try:
            topics.first.wait_for(state="visible", timeout=3000)
        except PlaywrightTimeoutError:
            continue
        tp_count = topics.count()
        for tp_idx in range(tp_count):
            item = topics.nth(tp_idx)
            raw_txt = item.inner_text().strip()
            if target_norm in _norm(raw_txt):
                item.scroll_into_view_if_needed()
                item.click()
                _close_contents_popup(page)
                return raw_txt
    _close_contents_popup(page)
    return None


def apply_class_map(page: Page, class_map_key: str = "default") -> dict:
    entry = get_class_map(class_map_key)
    if entry.get("skip_class_selection"):
        return entry
    ok = select_class_by_ui(page, entry["grade"], entry.get("division", "A"), entry["subject"])
    assert ok, f"DATA MISSING: Class {entry['grade']} {entry.get('division', '')} {entry['subject']} not available"

    if entry.get("topic_title"):
        selected = select_topic_by_title(page, entry["topic_title"])
        assert selected is not None, f"DATA MISSING: Topic title '{entry['topic_title']}' not found for {class_map_key}"
    elif entry.get("topic_label"):
        selected = select_topic_by_label(page, entry["topic_label"])
        if selected is None:
            selected = select_topic_by_index(page, entry.get("chapter_index", 0), entry.get("topic_index", 0))
            assert selected is not None, f"DATA MISSING: Topic '{entry['topic_label']}' not found for {class_map_key}"
    else:
        selected = select_topic_by_index(page, entry.get("chapter_index", 0), entry.get("topic_index", 0))
        assert selected is not None, f"DATA MISSING: Topic ({entry.get('chapter_index', 0)}, {entry.get('topic_index', 0)}) not found for {class_map_key}"

    _close_contents_popup(page)
    wait_for_board_to_settle(page)
    return entry


# --- Playlist & Cleanup Helpers ---
def ensure_playlist_visible(page: Page) -> None:
    drawer = page.locator('[data-qa-id="playlist-drawer"]')
    drawer_btn = page.locator('[data-qa-id="playlist-drawer-btn"]')
    for _ in range(4):
        cls = drawer.get_attribute("class") or ""
        btn_txt = (drawer_btn.inner_text() if drawer_btn.count() > 0 else "").upper()
        if "hidden" not in cls.split() and "SHOW" not in btn_txt:
            return
        toggle = (
            page.get_by_role("button", name=re.compile(r"maximise playlist|maximize playlist", re.I))
            .or_(drawer_btn)
            .first
        )
        toggle.click(force=True)
        try:
            expect(drawer).not_to_have_class(re.compile(r"\bhidden\b"), timeout=1500)
            return
        except AssertionError:
            pass
    expect(drawer).not_to_have_class(re.compile(r"\bhidden\b"), timeout=10000)


def playlist_cards(page: Page) -> Locator:
    return page.locator(
        '[data-qa-id="playlist-resource-card"], [data-qa-id="playlist-asset-card"], [data-qa-id="playlist-quiz-card"] .resource-card'
    ).filter(visible=True)


def settled_card_titles(page: Page) -> list[str]:
    prev = None
    for _ in range(10):
        cur = [re.sub(r"\s+", " ", t).strip() for t in playlist_cards(page).all_inner_texts()]
        if cur == prev:
            return cur
        prev = cur
        page.wait_for_timeout(600)
    return prev or []


def draw_shape(page: Page, shape_id: str, start=(400, 280), end=(560, 390)) -> Locator:
    before = board_paths(page).count()
    panel = open_tool_panel(page, "gtShapes")
    click_visual(page, panel.locator(f'[data-qa-id="toolbar-shape-{shape_id}"]'))
    box = svg_board(page).bounding_box()
    assert box is not None, "Whiteboard SVG has no bounding box"
    page.mouse.move(box["x"] + start[0], box["y"] + start[1])
    page.mouse.down()
    page.mouse.move(box["x"] + end[0], box["y"] + end[1], steps=10)
    page.mouse.up()
    expect(board_paths(page)).not_to_have_count(before, timeout=5000)
    return stable_path(page, board_paths(page).last)


def hex_to_rgb(hex_colour: str) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgb({r}, {g}, {b})"


def select_path(page: Page, path_locator: Locator) -> Locator:
    activate_tool(page, "gtSelect")
    box = path_locator.first.bounding_box()
    assert box is not None, "Path has no bounding box"
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    return path_locator.first


def select_text(page: Page, text_locator: Locator) -> Locator:
    activate_tool(page, "gtSelect")
    box = text_locator.first.bounding_box()
    assert box is not None, "Text box has no bounding box"
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    return text_locator.first


def delete_path(page: Page, path_locator: Locator) -> None:
    """Delete a whiteboard SVG path via gtSelect + Delete if still attached."""
    if path_locator.count() == 0:
        return
    activate_tool(page, "gtSelect")
    box = path_locator.first.bounding_box()
    if box:
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.keyboard.press("Delete")


def delete_text(page: Page, text_locator: Locator) -> None:
    """Delete a whiteboard text box via gtSelect + Delete if still attached."""
    if text_locator.count() == 0:
        return
    activate_tool(page, "gtSelect")
    box = text_locator.first.bounding_box()
    if box:
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.keyboard.press("Delete")


def close_players(page: Page) -> None:
    """Close any open player dialogs (whiteboard, modal, etc.) cleanly."""
    wb_close = page.locator("mat-dialog-container button.wb-switch__close").filter(visible=True).first
    if wb_close.is_visible():
        wb_close.click(force=True)
    for _ in range(3):
        dlg = page.locator("mat-dialog-container").filter(visible=True)
        if dlg.count() == 0:
            break
        page.keyboard.press("Escape")


def cleanup_owned_asset(page: Page, title: str) -> None:
    """Remove a teacher-created playlist card by title if visible."""
    ensure_playlist_visible(page)
    card = playlist_cards(page).filter(has_text=title).first
    if card.count() == 0:
        return
    remove_btn = card.locator('[data-qa-id="playlist-remove-resource-btn"], button[aria-label*="delete" i], button[aria-label*="remove" i]').first
    if remove_btn.is_visible():
        remove_btn.click(force=True)
        confirm = page.get_by_role("button", name=re.compile(r"delete|remove|confirm|yes", re.I)).first
        if confirm.is_visible():
            confirm.click(force=True)


def open_playlist_options(page: Page) -> None:
    opts = page.locator('[data-qa-id="playlist-filter-menu-select"]')
    if not opts.first.is_visible():
        page.locator('[data-qa-id="playlist-resource-nav-filter-menu"]').click(force=True)
    opts.first.wait_for(state="visible", timeout=5000)


def close_playlist_options(page: Page) -> None:
    opts = page.locator('[data-qa-id="playlist-filter-menu-select"]')
    if opts.first.is_visible():
        page.locator('[data-qa-id="playlist-resource-nav-filter-menu"]').click(force=True)
    expect(opts.first).to_be_hidden(timeout=5000)

