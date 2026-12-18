"""Start of the program: python main.py <issue> --fixed <version>

To see only the plan of the analyst: python main.py <issue> --analyse
"""

import argparse
import sys

from dotenv import load_dotenv

from issue_tester.analyst import Plan, analyse
from issue_tester.config import RUNS_PER_VERSION, TESTS_FOLDER
from issue_tester.generator import GeneratorError, generate_test
from issue_tester.github_client import GitHubError, Issue, get_issue
from issue_tester.llm_client import LlmError
from issue_tester.playwright_runner import PlaywrightError, Status, run_test
from issue_tester.shop import ShopError, running_shop
from issue_tester.verdict import Verdict, decide, is_reproduced

ERRORS = (GitHubError, LlmError, ShopError, GeneratorError, PlaywrightError)


def main() -> int:
    """Retest one bug issue. Return 0 on success, 1 on failure."""
    load_dotenv()  # read the keys from the file .env
    arguments = parse_arguments()
    try:
        issue = get_issue(arguments.issue)
        print(f"Issue #{issue.number}: {issue.title}")
        problem = find_problem(issue)
        if problem:
            print(f"Stopped: issue #{issue.number} {problem}.")
            return 1
        test = arguments.test
        if not test:
            plan = analyse(issue)
            print_plan(plan)
            if arguments.analyse:
                return 0
            test = generate_test(issue, plan, arguments.fixed)
            print((TESTS_FOLDER / test).read_text(encoding="utf-8"))
        verdict = retest(issue.affected_versions, arguments.fixed, test)
    except ERRORS as error:
        print(f"Stopped: {error}")
        return 1
    print(f"Verdict: {verdict.value}")
    return 0


def parse_arguments() -> argparse.Namespace:
    """Read what the person typed after `python main.py`."""
    parser = argparse.ArgumentParser(description="Retest a bug issue.")
    parser.add_argument("issue", type=int, help="number of the GitHub issue")
    parser.add_argument("--analyse", action="store_true", help="only show the plan")
    parser.add_argument("--fixed", help="version with the fix, e.g. 1.2")
    parser.add_argument("--test", help="use this test instead of writing one")
    arguments = parser.parse_args()
    if not arguments.analyse and not arguments.fixed:
        parser.error("--fixed is needed, unless you use --analyse")
    return arguments


def find_problem(issue: Issue) -> str:
    """Say why the issue cannot be retested; empty text means it can."""
    if "bug" not in issue.labels:
        return "does not have the label 'bug'"
    if not issue.affected_versions:
        return "does not name any affected version"
    return ""


def print_plan(plan: Plan) -> None:
    """Print the plan of the analyst in a readable form."""
    print(f"Missing: {', '.join(plan.missing) or 'nothing'}")
    print(plan.as_text())
    print(f"Tokens: {plan.tokens}, cost: ${plan.cost:.5f}")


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
    if result.message:
        print(f"       {result.message}")
    return runs


if __name__ == "__main__":
    sys.exit(main())