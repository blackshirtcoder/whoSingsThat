"""Launch and identify the Firefox used by a browser regression."""

import os
from importlib.metadata import version
from pathlib import Path

from playwright.sync_api import Browser, BrowserType


def launch_firefox(firefox: BrowserType, executable: Path | None = None) -> Browser:
    """Use the explicit path, the shared override, or Playwright's default."""
    browser = firefox.launch(
        executable_path=executable or os.environ.get("WST_TEST_FIREFOX")
    )
    print(f"Firefox {browser.version}, Playwright {version('playwright')}", flush=True)
    return browser
