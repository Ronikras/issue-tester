"""The bug fix scenario: from an issue to a verdict, a comment and a label."""

from issue_tester.analyst import Plan, analyse
from issue_tester.config import RUNS_PER_VERSION, TESTS_FOLDER
from issue_tester.generator import GeneratedTest, GeneratorError, generate_test
from issue_tester.github_client import (
    GitHubError,
    Issue,
    open_pull_request,
    post_comment,
    set_status_label,
)
from issue_tester.llm_client import LlmError
from issue_tester.playwright_runner import PlaywrightError, Status, run_test
from issue_tester.reporter import (
    VersionResult,
    missing_info_comment,
    pull_request_text,
    report_comment,
    stopped_comment,
)
from issue_tester.run_record import RunRecord
from issue_tester.shop import ShopError, running_shop
from issue_tester.verdict import Verdict, decide, is_reproduced

# Problems during a run; the run then ends as inconclusive
RUN_ERRORS = (LlmError, ShopError, GeneratorError, PlaywrightError)


def find_problem(issue: Issue) -> str:
    """Say why the issue cannot be retested; empty text means it can."""
    if "bug" not in issue.labels:
        return "does not have the label 'bug'"
    if not issue.affected_versions:
        return "does not name any affected version"
    return ""


def run_bug_fix(
    issue: Issue, fixed_version: str, test_file: str, evaluation: bool
) -> None:
    """Retest one bug issue and always keep a run record.

    In the evaluation mode, an incomplete issue does not stop the run,
    and nothing is written to GitHub: the result is only in the run record.
    """
    mode = "evaluation" if evaluation else "normal"
    record = RunRecord(issue.number, mode, fixed_version)
    try:
        _run_and_report(issue, fixed_version, test_file, record)
    finally:
        print(f"Run record: {record.save()}")


def _run_and_report(
    issue: Issue, fixed_version: str, test_file: str, record: RunRecord
) -> None:
    """Retest the issue and tell the result in it (not in the evaluation mode)."""
    evaluation = record.mode == "evaluation"
    if not evaluation:
        set_status_label(issue, "retest-running")

    text, label = _retest_or_stop(issue, fixed_version, test_file, record)
    record.verdict = label
    record.report = text

    if not evaluation:
        post_comment(issue.number, text)
        set_status_label(issue, label)
        print(f"Comment written, label set: {label}")


def _retest_or_stop(
    issue: Issue, fixed_version: str, test_file: str, record: RunRecord
) -> tuple[str, str]:
    """Do the retest; if it breaks, say so instead of stopping the program."""
    try:
        return _retest(issue, fixed_version, test_file, record)
    except RUN_ERRORS as error:
        print(f"Stopped: {error}")
        record.error = str(error)
        return stopped_comment(str(error)), Verdict.INCONCLUSIVE.value


def _retest(
    issue: Issue, fixed_version: str, test_file: str, record: RunRecord
) -> tuple[str, str]:
    """Get a test and check it on the versions; return the comment and the label."""
    if test_file:  # a ready test was given, so no AI is needed
        return _check_test(issue, fixed_version, test_file, None, None, record)

    plan = analyse(issue)
    record.add_plan(plan)
    print(plan.as_text())
    if plan.missing:
        print(f"Missing: {', '.join(plan.missing)}")
        if record.mode == "normal":
            return missing_info_comment(plan.missing), "needs-info"

    test = generate_test(issue, plan, fixed_version)
    record.add_test(test)
    return _check_test(issue, fixed_version, test.path, plan, test, record)


def _check_test(
    issue: Issue,
    fixed_version: str,
    test_file: str,
    plan: Plan | None,
    test: GeneratedTest | None,
    record: RunRecord,
) -> tuple[str, str]:
    """Run the test on the versions, decide and offer the test in a pull request."""
    record.test_file = test_file
    results = check_versions(issue.affected_versions, fixed_version, test_file)
    record.add_results(results)
    verdict = decide_verdict(results)
    print(f"Verdict: {verdict.value}")

    pull_request = ""
    caught = verdict in (Verdict.FIX_VERIFIED, Verdict.PROBABLE_DEFECT)
    if test and caught and record.mode == "normal":
        pull_request = propose_test(issue, test, verdict)
        record.pull_request = pull_request
    evaluation = record.mode == "evaluation"
    text = report_comment(
        verdict, results, plan, test, test_file, pull_request, evaluation
    )
    return text, verdict.value


def decide_verdict(results: list[VersionResult]) -> Verdict:
    """Split the results into affected and fixed versions and apply the rules."""
    affected = []
    fixed = []
    for result in results:
        if result.is_fixed:
            fixed = result.statuses
        else:
            affected.append(result.statuses)
    return decide(affected, fixed)


def propose_test(issue: Issue, test: GeneratedTest, verdict: Verdict) -> str:
    """Open a pull request with the test; a failure here does not stop the run."""
    content = (TESTS_FOLDER / test.path).read_text(encoding="utf-8")
    description = pull_request_text(issue.number, verdict)
    try:
        link = open_pull_request(issue, test.path, content, description)
    except GitHubError as error:
        problem = f"the pull request could not be opened: {error}"
        print(problem)
        return problem
    print(f"Pull request: {link}")
    return link


def check_versions(
    affected_versions: list[str], fixed_version: str, test_file: str
) -> list[VersionResult]:
    """Run the test on the affected versions, then on the fixed one."""
    print(f"Affected versions: {', '.join(affected_versions)}")
    results = []
    for version in affected_versions:
        results.append(run_on_version(version, test_file, is_fixed=False))

    if is_reproduced([result.statuses for result in results]):
        print("Fixed version:")
        results.append(run_on_version(fixed_version, test_file, is_fixed=True))
    return results


def run_on_version(version: str, test_file: str, is_fixed: bool) -> VersionResult:
    """Start one version of the shop and run the test on it several times."""
    statuses, message = [], ""
    with running_shop(version):
        for _ in range(RUNS_PER_VERSION):
            result = run_test(test_file)
            statuses.append(result.status)
            if result.message:
                message = result.message
            if is_fixed and result.status is Status.PASSED:
                break  # one pass on the fixed version is enough
    print(f"  {version}  {', '.join(status.value for status in statuses)}")
    if message:
        print(f"       {message}")
    return VersionResult(version, is_fixed, statuses, message)


def show_plan(issue: Issue) -> None:
    """Only ask the analyst and print the plan; nothing is written to GitHub."""
    plan = analyse(issue)
    print(f"Missing: {', '.join(plan.missing) or 'nothing'}")
    print(plan.as_text())
    print(f"Tokens: {plan.tokens}, cost: ${plan.cost:.5f}")