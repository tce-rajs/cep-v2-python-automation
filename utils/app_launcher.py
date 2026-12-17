"""Beginner-friendly Electron desktop app launcher for Python Playwright."""
import asyncio
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import BrowserContext, Page, Playwright
from playwright.sync_api._generated import BrowserContext as SyncBrowserContext

from config.test_data import get_env

CLIENT_EXE = Path(
    os.environ.get(
        "CLASSEDGE_CLIENT_EXE",
        str((Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") else Path.home() / "AppData" / "Local") / "Programs" / "tceclient" / "Tata ClassEdge School.exe"),
    )
)
SETTINGS_PATH = Path(os.environ.get("TCE_SETTINGS_PATH", r"C:\Users\Public\tce_settings.json"))
MAX_LAUNCH_ATTEMPTS = 3


def _normalize_url(url: str) -> str:
    return url.rstrip("/").lower()


def verify_client_settings() -> str:
    base_url = get_env("BASE_URL", required=True)
    if not CLIENT_EXE.exists():
        raise FileNotFoundError(f"Tata ClassEdge School.exe not found at {CLIENT_EXE}")
    if not SETTINGS_PATH.exists():
        raise FileNotFoundError(f"Client settings not found at {SETTINGS_PATH}")

    settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    profiles = settings.get("profiles") or []
    if len(profiles) != 1:
        raise RuntimeError(f"Expected 1 client profile in {SETTINGS_PATH}, found {len(profiles)}")
    if _normalize_url(profiles[0].get("path", "")) != _normalize_url(base_url):
        raise RuntimeError(f"Client profile URL does not match BASE_URL ({base_url})")
    return base_url


def _matches_target(page_url: str, target_url: str) -> bool:
    cur = urlparse(page_url)
    tgt = urlparse(target_url)
    return cur.scheme == tgt.scheme and cur.netloc == tgt.netloc and cur.path.startswith(tgt.path.rstrip("/"))


def _kill_stray_clients() -> None:
    subprocess.run(
        ["taskkill", "/F", "/IM", "Tata ClassEdge School.exe"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def _close_context_safely(playwright: Playwright, context: BrowserContext, timeout_sec: float = 5.0) -> None:
    """Close BrowserContext with a bounded timeout so Electron cannot deadlock teardown."""
    async def _do_close():
        await asyncio.wait_for(context._impl_obj.close(reason=None), timeout=timeout_sec)

    try:
        playwright._sync(_do_close())
    except Exception:
        pass


class ElectronClient:
    """Holds the running Electron app, Playwright BrowserContext, and active Page."""

    def __init__(self, playwright: Playwright, app_channel, context: BrowserContext, page: Page):
        self.playwright = playwright
        self.app_channel = app_channel
        self.context = context
        self.page = page

    def __enter__(self) -> "ElectronClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        _close_context_safely(self.playwright, self.context, timeout_sec=5.0)
        _kill_stray_clients()


def _dismiss_stale_connection_overlay(page: Page) -> None:
    """Dismiss a transient offline/connection overlay if it rendered before the webview settled."""
    try:
        overlay = page.locator("text=/connection error|unable to connect|no internet/i").first
        if overlay.is_visible():
            retry_btn = page.get_by_role("button", name="Retry").or_(page.get_by_role("button", name="OK")).first
            if retry_btn.is_visible():
                retry_btn.click(force=True)
    except Exception:
        pass


def _launch_once(playwright: Playwright, base_url: str, timeout_sec: int) -> ElectronClient:
    electron = playwright._impl_obj._initializer["electron"]
    clean_env = [{"name": k, "value": v} for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"]

    async def _do_launch():
        app_ch = await electron._call(
            "launch",
            {"executablePath": str(CLIENT_EXE), "args": ["--env=qa"], "env": clean_env},
            None,
            lambda r: r["electronApplication"],
        )
        ctx_ch = app_ch._object._initializer["context"]
        return app_ch, ctx_ch._object

    app_ch, ctx_impl = playwright._sync(_do_launch())
    context = SyncBrowserContext(ctx_impl)

    deadline = time.time() + timeout_sec
    teach_page = None
    while time.time() < deadline:
        for pg in context.pages:
            if _matches_target(pg.url, base_url):
                teach_page = pg
                break
        if teach_page is not None:
            break
        if context.pages:
            context.pages[0].wait_for_timeout(400)
        else:
            time.sleep(0.4)

    if teach_page is None:
        seen = [pg.url for pg in context.pages]
        _close_context_safely(playwright, context, timeout_sec=3.0)
        _kill_stray_clients()
        raise TimeoutError(f"Teach window ({base_url}) did not open within {timeout_sec}s. Seen: {seen}")

    teach_page.set_default_timeout(15000)
    try:
        teach_page.wait_for_load_state("domcontentloaded", timeout=15000)
        _dismiss_stale_connection_overlay(teach_page)
        teach_page.locator('[data-qa-id="toolbar-tool-gtSelect"]').wait_for(state="visible", timeout=30000)
    except Exception:
        _close_context_safely(playwright, context, timeout_sec=3.0)
        _kill_stray_clients()
        raise
    return ElectronClient(playwright, app_ch, context, teach_page)


def launch_electron_client(playwright: Playwright, timeout_sec: int = 35, max_attempts: int = MAX_LAUNCH_ATTEMPTS) -> ElectronClient:
    base_url = verify_client_settings()
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        _kill_stray_clients()
        time.sleep(0.5)
        try:
            return _launch_once(playwright, base_url, timeout_sec)
        except Exception as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            time.sleep(1.0)
    assert last_exc is not None
    raise last_exc
