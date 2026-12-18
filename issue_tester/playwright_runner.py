"""Running one Playwright test and understanding its result."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from enum import Enum

from issue_tester.config import SECRETS, TESTS_FOLDER

TEST_TIMEOUT_SECONDS = 120

# The test could not even begin: no browser, or the shop's data were not reset.
SETUP_ERRORS = (
    "Error: browserType.launch",
    "Error: apiRequestContext",
    "Error: reset failed",
)


class PlaywrightError(Exception):
    """The test could not be started, so there is no result."""


class Status(Enum):
    """The three ways in which one run of a test can end."""

    PASSED = "passed"
    CHECK_FAILED = "check failed"
    TEST_ERROR = "test error"


@dataclass
class RunResult:
    """The result of one run; both texts are empty when the test passed."""

    status: Status
    message: str = ""  # one line for a person
    details: str = ""  # everything Playwright wrote, for the agent


def run_test(test_file: str) -> RunResult:
    """Run one test file once against the shop that is running now."""
    if not (TESTS_FOLDER / test_file).is_file():
        raise PlaywrightError(f"Test {TESTS_FOLDER / test_file} does not exist.")
    return _read_report(_run_playwright(test_file))


def _run_playwright(test_file: str) -> dict:
    """Run Playwright in the folder with the tests and return its report."""
    # the code of the test was written by a model, so it must not see our keys
    environment = {}
    for name, value in os.environ.items():
        if name not in SECRETS:
            environment[name] = value
    command = [
        "npx", "--no", "playwright", "test", test_file,
        "--retries=0",
        "--reporter=json",
    ]
    try:
        result = subprocess.run(
            command,
            cwd=TESTS_FOLDER,
            env=environment,
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
        )
        return json.loads(result.stdout)
    except FileNotFoundError as error:
        raise PlaywrightError("Node.js is not installed.") from error
    except subprocess.TimeoutExpired as error:
        raise PlaywrightError("Playwright did not finish in time.") from error
    except json.JSONDecodeError as error:
        raise PlaywrightError(f"Playwright failed:\n{result.stderr.strip()}") from error


def _read_report(report: dict) -> RunResult:
    """Turn the report of Playwright into one of the three results."""
    if report["errors"]:  # the file cannot be read, e.g. a missing bracket
        message = _remove_colours(report["errors"][0]["message"])
        return RunResult(Status.TEST_ERROR, _short_reason(message), message)

    test = report["suites"][0]["specs"][0]["tests"][0]
    if test["status"] == "expected":
        return RunResult(Status.PASSED)
    if test["status"] == "skipped":
        return RunResult(Status.TEST_ERROR, "The test was skipped.")

    errors = test["results"][0]["errors"]
    return _classify([_remove_colours(error["message"]) for error in errors])


def _remove_colours(text: str) -> str:
    """Remove the codes that colour text in a terminal, e.g. \\x1b[31m for red."""
    return re.sub(r"\x1b\[\d+m", "", text)


def _classify(messages: list[str]) -> RunResult:
    """Decide whether a check failed or the test broke before it."""
    reason = _short_reason(messages[-1])
    details = "\n".join(messages)
    if reason.startswith(SETUP_ERRORS):
        raise PlaywrightError(f"The test could not begin. {reason}")
    if any(_is_failed_check(text) for text in messages):
        return RunResult(Status.CHECK_FAILED, reason, details)
    return RunResult(Status.TEST_ERROR, reason, details)


def _is_failed_check(message: str) -> bool:
    """Return True if one line of the message starts with "expect("."""
    for line in message.splitlines():
        if line.startswith(("expect(", "Error: expect(")):
            return True
    return False


def _short_reason(message: str) -> str:
    """Take the first line of an error and the element it is about."""
    lines = message.splitlines()
    for line in lines:
        if line.startswith("Locator:"):
            return f"{lines[0]}, {line}"
    return lines[0]