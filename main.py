"""Start of the program: python main.py <issue number> --fixed <version>"""

import argparse
import sys

from issue_tester.github_client import GitHubError, Issue, get_issue
from issue_tester.shop import ShopError, running_shop


def main() -> int:
    """Read one bug issue and start the fixed version of the shop. Return 0 on success, 1 on failure."""
    arguments = parse_arguments()
    try:
        issue = get_issue(arguments.issue)
        if "bug" not in issue.labels:
            print(f"Stopped: issue #{issue.number} does not have the label 'bug'.")
            return 1
        print_issue(issue)
        try_shop(arguments.fixed)
    except (GitHubError, ShopError) as error:
        print(f"Stopped: {error}")
        return 1
    return 0


def parse_arguments() -> argparse.Namespace:
    """Read what the person typed after `python main.py`."""
    parser = argparse.ArgumentParser(description="Retest a bug issue.")
    parser.add_argument("issue", type=int, help="number of the GitHub issue")
    parser.add_argument("--fixed", required=True, help="version with the fix, e.g. 1.2")
    return parser.parse_args()


def print_issue(issue: Issue) -> None:
    """Print the issue in a readable form."""
    print(f"Issue #{issue.number}: {issue.title}")
    print(f"Labels: {', '.join(issue.labels)}")
    print()
    print(issue.body)


def try_shop(version: str) -> None:
    """Start one version of the shop and stop it again."""
    print(f"\nStarting shop {version} (the first build can take a minute)...")
    with running_shop(version) as url:
        print(f"Shop {version} is running: {url}")
    print(f"Shop {version} is stopped.")


if __name__ == "__main__":
    sys.exit(main())