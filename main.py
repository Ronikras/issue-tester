"""Start of the program.

Retest an issue:              python main.py <issue> --fixed <version>
Retest with a ready test:     python main.py <issue> --fixed <version> --test <file>
See only the analyst's plan:  python main.py <issue> --analyse
Evaluation, nothing written:  python main.py <issue> --fixed <version> --evaluation
"""

import argparse
import sys

from dotenv import load_dotenv

from issue_tester.github_client import GitHubError, get_issue
from issue_tester.scenario import find_problem, run_bug_fix, show_plan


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
        if arguments.analyse:
            show_plan(issue)
        else:
            test = arguments.test or ""
            run_bug_fix(issue, arguments.fixed, test, arguments.evaluation)
    except GitHubError as error:
        print(f"Stopped: {error}")
        return 1
    return 0


def parse_arguments() -> argparse.Namespace:
    """Read what the person typed after `python main.py`."""
    parser = argparse.ArgumentParser(description="Retest a bug issue.")
    parser.add_argument("issue", type=int, help="number of the GitHub issue")
    parser.add_argument("--analyse", action="store_true", help="only show the plan")
    parser.add_argument(
        "--evaluation", action="store_true", help="do not stop, write nothing"
    )
    parser.add_argument("--fixed", help="version with the fix, e.g. 1.2")
    parser.add_argument("--test", help="use this test instead of writing one")
    arguments = parser.parse_args()
    if not arguments.analyse and not arguments.fixed:
        parser.error("--fixed is needed, unless you use --analyse")
    return arguments


if __name__ == "__main__":
    sys.exit(main())