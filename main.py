"""Start of the program: python main.py <issue> --fixed <version> --test <file>"""

import argparse
import sys

from issue_tester.config import RUNS_PER_VERSION
from issue_tester.github_client import GitHubError, Issue, get_issue
from issue_tester.playwright_runner import PlaywrightError, Status, run_test
from issue_tester.shop import ShopError, running_shop
from issue_tester.verdict import Verdict, decide, is_reproduced


def main() -> int:
    """Retest one bug issue. Return 0 if there is a verdict, 1 if not."""
    arguments = parse_arguments()
    try:
        issue = get_issue(arguments.issue)
        print(f"Issue #{issue.number}: {issue.title}")
        problem = find_problem(issue)
        if problem:
            print(f"Stopped: issue #{issue.number} {problem}.")
            return 1
        verdict = retest(issue.affected_versions, arguments.fixed, arguments.test)
    except (GitHubError, ShopError, PlaywrightError) as error:
        print(f"Stopped: {error}")
        return 1
    print(f"Verdict: {verdict.value}")
    return 0


def parse_arguments() -> argparse.Namespace:
    """Read what the person typed after `python main.py`."""
    parser = argparse.ArgumentParser(description="Retest a bug issue.")
    parser.add_argument("issue", type=int, help="number of the GitHub issue")
    parser.add_argument("--fixed", required=True, help="version with the fix, e.g. 1.2")
    parser.add_argument("--test", required=True, help="test file, e.g. tests/a.spec.ts")
    return parser.parse_args()


def find_problem(issue: Issue) -> str:
    """Say why the issue cannot be retested; empty text means it can."""
    if "bug" not in issue.labels:
        return "does not have the label 'bug'"
    if not issue.affected_versions:
        return "does not name any affected version"
    return ""


def retest(affected_versions: list[str], fixed_version: str, test: str) -> Verdict:
    """Run the test on the affected versions, then on the fixed one."""
    print(f"Affected versions: {', '.join(affected_versions)}")
    affected = []
    for version in affected_versions:
        affected.append(run_on_version(version, test))

    fixed = []
    if is_reproduced(affected):
        print("Fixed version:")
        fixed = run_on_version(fixed_version, test, stop_after_pass=True)
    return decide(affected, fixed)


def run_on_version(
    version: str, test: str, stop_after_pass: bool = False
) -> list[Status]:
    """Start one version of the shop and run the test on it several times."""
    runs = []
    with running_shop(version):
        for _ in range(RUNS_PER_VERSION):
            result = run_test(test)
            runs.append(result.status)
            if stop_after_pass and result.status is Status.PASSED:
                break
    print(f"  {version}  {', '.join(status.value for status in runs)}")
    return runs


if __name__ == "__main__":
    sys.exit(main())