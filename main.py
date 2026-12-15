"""Start of the program: python main.py <issue number>"""

import argparse
import sys

from github_client import GitHubError, Issue, get_issue


def main() -> int:
    """Read one bug issue and print it. Return 0 on success, 1 on failure."""
    parser = argparse.ArgumentParser(description="Retest a bug issue.")
    parser.add_argument("issue", type=int, help="number of the GitHub issue")
    arguments = parser.parse_args()

    try:
        issue = get_issue(arguments.issue)
    except GitHubError as error:
        print(f"Stopped: {error}")
        return 1

    if "bug" not in issue.labels:
        print(f"Stopped: issue #{issue.number} does not have the label 'bug'.")
        return 1

    print_issue(issue)
    return 0


def print_issue(issue: Issue) -> None:
    """Print the issue in a readable form."""
    print(f"Issue #{issue.number}: {issue.title}")
    print(f"Labels: {', '.join(issue.labels)}")
    print()
    print(issue.body)


if __name__ == "__main__":
    sys.exit(main())