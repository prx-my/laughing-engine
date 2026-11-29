"""Screenshot one page. Run as its own process so Playwright gets a normal event loop:

    python shoot.py <url> <out.png> <width> <height>

A Shopify storefront password, if needed, comes in SHOOT_STORE_PASSWORD (not argv, so it never shows in ps).

Uses the Microsoft Edge (or Chrome) already installed, so no browser download is needed.
"""

import os
import sys

from playwright.sync_api import sync_playwright


def main() -> None:
    url, out, width, height = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:
                continue
        if browser is None:
            sys.exit("no browser: install Microsoft Edge or Chrome")
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="networkidle", timeout=90_000)
        # Shopify development stores sit behind a storefront password page: enter it, then reload
        password = os.environ.get("SHOOT_STORE_PASSWORD")
        if password and page.url.rstrip("/").endswith("/password") and page.locator("input[type=password]").count():
            page.fill("input[type=password]", password)
            page.locator("input[type=password]").press("Enter")
            page.wait_for_load_state("networkidle", timeout=60_000)
            page.goto(url, wait_until="networkidle", timeout=90_000)
        page.wait_for_timeout(500)  # let fonts and the first animation settle
        page.screenshot(path=out, full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
