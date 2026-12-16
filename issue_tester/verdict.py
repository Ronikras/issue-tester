"""The rules that turn the results of a test into a verdict about the bug."""

from enum import Enum

from issue_tester.playwright_runner import Status


class Verdict(Enum):
    """The possible verdicts; the values are also the labels on GitHub."""

    FIX_VERIFIED = "fix-verified"
    PROBABLE_DEFECT = "probable-defect"
    NOT_REPRODUCED = "bug-not-reproduced"
    PARTIALLY_REPRODUCED = "partially-reproduced"
    FLAKY = "flaky"
    INCONCLUSIVE = "retest-inconclusive"


def is_reproduced(affected: list[list[Status]]) -> bool:
    """Return True if the test failed in every run on every affected version."""
    return all(Status.PASSED not in runs for runs in affected)


def decide(affected: list[list[Status]], fixed: list[Status]) -> Verdict:
    """Choose the verdict from the runs on the affected and the fixed version.

    The fixed version is not tested when the bug was not reproduced, so its list is empty then.
    """
    if is_reproduced(affected):
        return _decide_on_fixed(fixed)
    if any(_is_flaky(runs) for runs in affected):
        return Verdict.FLAKY
    if all(_all_passed(runs) for runs in affected):
        return Verdict.NOT_REPRODUCED
    return Verdict.PARTIALLY_REPRODUCED


def _decide_on_fixed(runs: list[Status]) -> Verdict:
    """Choose the verdict for a bug that was reproduced."""
    if _all_passed(runs):
        return Verdict.FIX_VERIFIED
    if _is_flaky(runs):
        return Verdict.FLAKY
    if all(status is Status.CHECK_FAILED for status in runs):
        return Verdict.PROBABLE_DEFECT
    return Verdict.INCONCLUSIVE


def _all_passed(runs: list[Status]) -> bool:
    """Return True if the test passed in every run."""
    return all(status is Status.PASSED for status in runs)


def _is_flaky(runs: list[Status]) -> bool:
    """Return True if the test passed in some runs and failed in others."""
    return Status.PASSED in runs and not _all_passed(runs)