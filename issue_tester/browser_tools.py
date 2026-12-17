"""What the agent can do in the browser, and how it sees the page."""

from collections.abc import Generator
from contextlib import contextmanager

from playwright.sync_api import Error, Page, Route, sync_playwright

from issue_tester.config import APP_URL

ACTION_TIMEOUT_MS = 5000
PAGE_UPDATE_MS = 500


@contextmanager
def open_browser() -> Generator[Page]:
    """Keep a browser open inside a `with` block."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(ACTION_TIMEOUT_MS)
        page.route("**/*", _allow_only_shop)
        try:
            yield page
        finally:
            browser.close()


def do_action(
    page: Page, action: str, role: str = "", name: str = "", value: str = ""
) -> str:
    """Do one action and return what the agent sees after it.

    A failed action is not an error of our program: the agent reads the reason
    and tries something else.
    """
    element = page.get_by_role(role, name=name, exact=True)
    try:
        if action == "open":
            page.goto(APP_URL + value)
        elif action == "click":
            element.click()
        elif action == "fill":
            element.fill(value)
        elif action == "select":
            element.select_option(value)
        else:
            return f"Unknown action: {action}"
    except Error as error:
        return f"The action failed: {error.message}\n\n{describe_page(page)}"
    return describe_page(page)


def describe_page(page: Page) -> str:
    """Describe the page as text: its address and the elements on it."""
    page.wait_for_timeout(PAGE_UPDATE_MS)  # let the page show the change
    address = page.url.removeprefix(APP_URL)
    return f"Page {address}\n{page.locator('body').aria_snapshot()}"


def _allow_only_shop(route: Route) -> None:
    """Block every request that does not go to the shop."""
    if route.request.url.startswith(f"{APP_URL}/"):
        route.continue_()
    else:
        route.abort()