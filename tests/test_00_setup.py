"""Setup Check: Verify Tata ClassEdge Client launches cleanly into Guest Mode."""
from playwright.sync_api import expect

from pages.client_helper import expect_guest_mode


def test_setup_01_guest_mode_launch(guest_page):
    expect_guest_mode(guest_page)
    logo = guest_page.locator('[data-qa-id="wb-header-logo-image"]')
    expect(logo).to_be_visible(timeout=10000)
