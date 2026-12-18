"""The texts of the comments that the system writes in an issue."""

import os
from dataclasses import dataclass

from issue_tester.analyst import Plan
from issue_tester.config import APP_REPOSITORY
from issue_tester.generator import GeneratedTest
from issue_tester.playwright_runner import Status
from issue_tester.verdict import Verdict

NOTE = "> Generated automatically. A person decides whether to close this issue."

TITLES = {
    Verdict.FIX_VERIFIED: "✅ Fix verified",
    Verdict.PROBABLE_DEFECT: "❌ Probable defect",
    Verdict.NOT_REPRODUCED: "⚪ Bug not reproduced",
    Verdict.PARTIALLY_REPRODUCED: "🟡 Partially reproduced",
    Verdict.FLAKY: "🟡 Flaky test",
    Verdict.INCONCLUSIVE: "⚪ Inconclusive",
}

SUMMARIES = {
    Verdict.FIX_VERIFIED: "The test failed on every affected version "
    "and passed on the fixed version.",
    Verdict.PROBABLE_DEFECT: "The test also fails at its check on the fixed "
    "version, so the fix may not work, or the test may be wrong.",
    Verdict.NOT_REPRODUCED: "The test passed on every affected version. "
    "Either it does not check the bug, or the bug cannot be reproduced.",
    Verdict.PARTIALLY_REPRODUCED: "The test failed on some affected versions "
    "and passed on others. The issue may name a wrong version, "
    "or the test may be imprecise.",
    Verdict.FLAKY: "The test gave different results on the same version, "
    "so its result cannot be trusted.",
    Verdict.INCONCLUSIVE: "The test failed on the fixed version before "
    "reaching its check, so the result is unclear.",
}

EXAMPLES = {
    "steps to reproduce": '1. Open the cart. 2. Click "Checkout".',
    "expected result": "The cart shows 1 item.",
    "actual result": "The cart still shows 2 items.",
}


@dataclass
class VersionResult:
    """All runs of the test on one version of the shop."""

    version: str
    is_fixed: bool
    statuses: list[Status]
    message: str  # why the last failed run failed; empty if all passed


def missing_info_comment(missing: list[str]) -> str:
    """Ask the reporter for the parts the issue does not have."""
    lines = ["## Automated retest: ℹ️ More information needed", NOTE, ""]
    lines.append("To write a test, the report needs:")
    for part in missing:
        lines.append(f"- **{part.capitalize()}**, for example: {EXAMPLES[part]}")
    lines += ["", "Please edit the issue and start the retest again."]
    return "\n".join(lines)


def stopped_comment(reason: str) -> str:
    """Say that the retest could not finish."""
    lines = ["## Automated retest: ⚪ Inconclusive", NOTE, ""]
    lines.append(f"The retest could not finish: {reason}")
    lines += ["", _run_link()]
    return "\n".join(lines)


def report_comment(
    verdict: Verdict,
    results: list[VersionResult],
    plan: Plan | None,
    test: GeneratedTest | None,
    test_file: str,
    pull_request: str,
    evaluation: bool,
) -> str:
    """Write the report of a finished retest."""
    lines = [f"## Automated retest: {TITLES[verdict]}", NOTE, ""]
    lines += [f"**Summary:** {SUMMARIES[verdict]}", ""]
    lines += _results_table(results)
    if plan:
        lines += ["", *_plan(plan)]
    if pull_request:
        lines += ["", f"**Test proposed in:** {pull_request}"]
    if evaluation:
        label_line = f"Status label: `{verdict.value}` (not set in the evaluation mode)"
    else:
        label_line = f"Status label set: `{verdict.value}`"
    lines += ["", label_line, ""]
    lines += _details(test, test_file)
    return "\n".join(lines)


def pull_request_text(issue_number: int, verdict: Verdict) -> str:
    """Describe the pull request with the new test."""
    lines = [f"Regression test for {APP_REPOSITORY}#{issue_number}.", ""]
    lines.append(f"Verdict of the retest: {TITLES[verdict]}.")
    lines += ["", "Generated automatically. Review the test before merging it."]
    return "\n".join(lines)


def _results_table(results: list[VersionResult]) -> list[str]:
    """Show the result on every version that was tested."""
    lines = ["| Version | Result | Runs |", "|---|---|---|"]
    for result in results:
        kind = "fixed" if result.is_fixed else "affected"
        failed = 0
        for status in result.statuses:
            if status is not Status.PASSED:
                failed += 1
        if failed:
            message = result.message.replace("|", "\\|")
            outcome = f"❌ {result.statuses[-1].value}: `{message}`"
        else:
            outcome = "✅ passed"
        if failed:
            runs = f"{failed} / {len(result.statuses)} failed"
        else:
            runs = f"{len(result.statuses)} / {len(result.statuses)} passed"
        lines.append(f"| {result.version} ({kind}) | {outcome} | {runs} |")
    return lines


def _plan(plan: Plan) -> list[str]:
    """Show what the test does and what it checks, as the analyst planned it."""
    lines = ["**Steps of the test**", ""]
    for number, step in enumerate(plan.steps, start=1):
        lines.append(f"{number}. {step}")
    lines += ["", f"**Check:** {plan.expected_result}"]
    if plan.missing:
        lines += ["", f"**Missing in the issue:** {', '.join(plan.missing)}"]
    return lines


def _details(test: GeneratedTest | None, test_file: str) -> list[str]:
    """Put the test and the costs into a block that is closed at first."""
    lines = ["<details><summary>Test and run details</summary>", ""]
    lines += [f"Test `{test_file}`", ""]
    if test:
        lines += ["```ts", test.code, "```", ""]
        lines.append(
            f"Agent: {test.actions} actions, {test.repairs} repairs, "
            f"{test.tokens} tokens, ${test.cost:.4f}"
        )
    lines += ["", _run_link(), "</details>"]
    return lines


def _run_link() -> str:
    """Link to the run on GitHub Actions, or say that it ran locally."""
    run_id = os.environ.get("GITHUB_RUN_ID")
    if not run_id:
        return "Run: local"
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    return f"Run: {server}/{repository}/actions/runs/{run_id}"