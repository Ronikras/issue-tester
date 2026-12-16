"""Communication with GitHub. No other file talks to the GitHub API."""

import os
from dataclasses import dataclass

import requests

from issue_tester.config import APP_REPOSITORY

API_URL = "https://api.github.com"


class GitHubError(Exception):
    """GitHub did not return the issue we asked for."""


@dataclass
class Issue:
    """The parts of a GitHub issue that the system works with."""

    number: int
    title: str
    labels: list[str]
    body: str


def get_issue(number: int) -> Issue:
    """Download one issue of the target application."""
    url = f"{API_URL}/repos/{APP_REPOSITORY}/issues/{number}"
    try:
        response = requests.get(url, headers=_headers(), timeout=30)
    except requests.RequestException as error:
        raise GitHubError("Cannot connect to GitHub.") from error

    if response.status_code == 404:
        raise GitHubError(f"Issue #{number} does not exist.")
    if not response.ok:
        raise GitHubError(f"GitHub returned error {response.status_code}.")

    data = response.json()
    # GitHub numbers issues and pull requests together.
    if "pull_request" in data:
        raise GitHubError(f"#{number} is a pull request, not an issue.")

    return Issue(
        number=data["number"],
        title=data["title"],
        labels=[label["name"] for label in data["labels"]],
        body=data["body"] or "",
    )


def _headers() -> dict[str, str]:
    """Build the request headers; the token is optional for reading."""
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers