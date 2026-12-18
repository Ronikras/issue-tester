"""Communication with GitHub. No other file talks to the GitHub API.

The system may only read an issue, write a comment and add or remove a label.
Nothing else is written here, so the system cannot close an issue or change code.
"""

import os
from dataclasses import dataclass

import requests

from issue_tester.config import APP_REPOSITORY, STATUS_LABELS

API_URL = "https://api.github.com"
VERSIONS_HEADING = "### Affected versions"  # comes from the issue form


class GitHubError(Exception):
    """GitHub did not do what we asked for."""


@dataclass
class Issue:
    """The parts of a GitHub issue that the system works with."""

    number: int
    title: str
    labels: list[str]
    body: str
    affected_versions: list[str]


def get_issue(number: int) -> Issue:
    """Download one issue of the target application."""
    url = f"{API_URL}/repos/{APP_REPOSITORY}/issues/{number}"
    try:
        response = requests.get(url, headers=_headers("GITHUB_TOKEN"), timeout=30)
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

    body = data["body"] or ""
    return Issue(
        number=data["number"],
        title=data["title"],
        labels=[label["name"] for label in data["labels"]],
        body=body,
        affected_versions=_read_affected_versions(body),
    )


def _read_affected_versions(body: str) -> list[str]:
    """Read the versions from their section, e.g. "1.1, 1.4"."""
    parts = body.split(VERSIONS_HEADING)
    if len(parts) == 1:  # the issue has no such section
        return []
    section = parts[1].split("###")[0].strip()
    if section in ("", "_No response_"):
        return []
    return [version.strip() for version in section.split(",")]


def post_comment(number: int, text: str) -> None:
    """Write a comment in the issue."""
    _write("POST", f"{number}/comments", {"body": text})


def set_status_label(issue: Issue, label: str) -> None:
    """Replace the status label of the issue; other labels stay."""
    for old in issue.labels:
        if old in STATUS_LABELS and old != label:
            _write("DELETE", f"{issue.number}/labels/{old}")
    if label not in issue.labels:
        _write("POST", f"{issue.number}/labels", {"labels": [label]})

    # keep our copy of the labels the same as on GitHub
    new_labels = []
    for old in issue.labels:
        if old not in STATUS_LABELS:  # "bug" and other labels stay
            new_labels.append(old)
    new_labels.append(label)
    issue.labels = new_labels


def _write(method: str, path: str, data: dict | None = None) -> None:
    """Send one change of an issue to GitHub."""
    url = f"{API_URL}/repos/{APP_REPOSITORY}/issues/{path}"
    try:
        response = requests.request(
            method, url, headers=_headers("APP_TOKEN"), json=data, timeout=30
        )
    except requests.RequestException as error:
        raise GitHubError("Cannot connect to GitHub.") from error
    if not response.ok:
        raise GitHubError(f"GitHub refused {method} {path}: {response.status_code}.")


def _headers(token_name: str) -> dict[str, str]:
    """Build the request headers with the token of this name, if there is one."""
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get(token_name)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers