"""The bug fix scenario: from an issue to a verdict, a comment and a label."""

from issue_tester.analyst import analyse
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


def run_bug_fix(issue: Issue, fixed_version: str, test_file: str) -> None:
    """Retest one bug issue and tell the result in the issue."""
    set_status_label(issue, "retest-running")
    try:
        text, label = _retest(issue, fixed_version, test_file)
    except RUN_ERRORS as error:
        print(f"Stopped: {error}")
        text = stopped_comment(str(error))
        label = Verdict.INCONCLUSIVE.value
    post_comment(issue.number, text)
    set_status_label(issue, label)
    print(f"Comment written, label set: {label}")


def _retest(issue: Issue, fixed_version: str, test_file: str) -> tuple[str, str]:
    """Do the steps of the scenario; return the comment and the label."""
    plan, test = None, None
    if not test_file:
        plan = analyse(issue)
        print(plan.as_text())
        if plan.missing:
            print(f"Missing: {', '.join(plan.missing)}")
            return missing_info_comment(plan.missing), "needs-info"
        test = generate_test(issue, plan, fixed_version)
        test_file = test.path

    results = check_versions(issue.affected_versions, fixed_version, test_file)
    affected, fixed = [], []
    for result in results:
        if result.is_fixed:
            fixed = result.statuses
        else:
            affected.append(result.statuses)
    verdict = decide(affected, fixed)
    print(f"Verdict: {verdict.value}")

    pull_request = ""
    if test and verdict in (Verdict.FIX_VERIFIED, Verdict.PROBABLE_DEFECT):
        pull_request = propose_test(issue, test, verdict)
    text = report_comment(verdict, results, plan, test, test_file, pull_request)
    return text, verdict.value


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