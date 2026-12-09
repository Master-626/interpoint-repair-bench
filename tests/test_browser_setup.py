"""Exercise optional browser setup without Playwright, Chromium or a network."""
import os
from types import SimpleNamespace
import unittest
from unittest import mock

import test_ui_browser as browser_tests


class FakePlaywrightError(Exception):
    """Stand-in for Playwright's error type, including when it is not installed."""


class BrowserSetupTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.api = mock.patch.object(
            browser_tests, "playwright_api", SimpleNamespace(Error=FakePlaywrightError)
        )
        self.api.start()
        self.addCleanup(self.api.stop)
        self.playwright = mock.Mock()

    def test_missing_playwright_is_optional(self):
        with mock.patch.object(browser_tests, "playwright_api", None):
            with self.assertRaisesRegex(unittest.SkipTest, "dependency not installed"):
                browser_tests.RepairDesk.setUpClass()

    def test_missing_playwright_fails_each_required_gate(self):
        for flag in ("ATLAS_REQUIRE_BROWSER", "LANE_REQUIRE_BROWSER"):
            with self.subTest(flag=flag), mock.patch.dict(os.environ, {flag: "1"}):
                with mock.patch.object(browser_tests, "playwright_api", None):
                    with self.assertRaisesRegex(RuntimeError, "browser gate requires"):
                        browser_tests.RepairDesk.setUpClass()

    def test_missing_default_browser_is_optional(self):
        self.playwright.chromium.launch.side_effect = FakePlaywrightError(
            "BrowserType.launch: Executable doesn't exist at /cache/chromium/chrome"
        )
        with self.assertRaisesRegex(unittest.SkipTest, "browser not installed"):
            browser_tests._launch_browser(self.playwright)
        self.playwright.chromium.launch.assert_called_once_with(executable_path=None)

    def test_missing_default_browser_fails_each_required_gate(self):
        self.playwright.chromium.launch.side_effect = FakePlaywrightError(
            "BrowserType.launch: Executable doesn't exist at /cache/chromium/chrome"
        )
        for flag in ("ATLAS_REQUIRE_BROWSER", "LANE_REQUIRE_BROWSER"):
            with self.subTest(flag=flag), mock.patch.dict(os.environ, {flag: "1"}):
                with self.assertRaises(FakePlaywrightError):
                    browser_tests._launch_browser(self.playwright)

    def test_explicit_missing_browser_path_fails(self):
        self.playwright.chromium.launch.side_effect = FakePlaywrightError(
            "BrowserType.launch: Executable doesn't exist at missing-browser"
        )
        with mock.patch.dict(os.environ, {"ATLAS_BROWSER_EXE": "missing-browser"}):
            with self.assertRaises(FakePlaywrightError):
                browser_tests._launch_browser(self.playwright)
        self.playwright.chromium.launch.assert_called_once_with(executable_path="missing-browser")

    def test_other_browser_launch_failures_are_not_skipped(self):
        self.playwright.chromium.launch.side_effect = FakePlaywrightError(
            "BrowserType.launch: Target page, context or browser has been closed"
        )
        with self.assertRaises(FakePlaywrightError):
            browser_tests._launch_browser(self.playwright)

    def test_other_exception_types_are_not_skipped(self):
        self.playwright.chromium.launch.side_effect = RuntimeError(
            "Executable doesn't exist at /cache/chromium/chrome"
        )
        with self.assertRaises(RuntimeError):
            browser_tests._launch_browser(self.playwright)

    def test_success_returns_browser_and_preserves_executable_selection(self):
        for path in (None, "custom-browser"):
            with self.subTest(path=path):
                self.playwright.reset_mock()
                self.playwright.chromium.launch.return_value = mock.sentinel.browser
                values = {} if path is None else {"ATLAS_BROWSER_EXE": path}
                with mock.patch.dict(os.environ, values):
                    self.assertIs(browser_tests._launch_browser(self.playwright), mock.sentinel.browser)
                self.playwright.chromium.launch.assert_called_once_with(executable_path=path)
