"""Communication with GitHub. No other file talks to the GitHub API.

In the application repository, the system may only read an issue, write a comment
and add or remove a label. In the test repository, it may only create a branch,
put a test file into it and open a pull request. Nothing else is written here,
so the system cannot close an issue, change the product or merge a pull request.
"""

import base64
import os
from dataclasses import dataclass

import requests

from issue_tester.config import (
    APP_REPOSITORY,
    STATUS_LABELS,
    TESTS_MAIN_BRANCH,
    TESTS_REPOSITORY,
)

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


def open_pull_request(issue: Issue, test_file: str, code: str, text: str) -> str:
    """Offer the test in a pull request to the test repository; return its link."""
    branch = f"issue-{issue.number}"
    title = f"Add regression test for issue #{issue.number}"
    _create_branch(branch)
    _put_file(branch, test_file, code, title)

    data = {"title": title, "head": branch, "base": TESTS_MAIN_BRANCH, "body": text}
    response = _send("POST", f"{_tests_url()}/pulls", "TESTS_TOKEN", data)
    if response.status_code == 422:  # GitHub cannot open a new pull request
        return _find_open_pull_request(branch)
    return _check(response)["html_url"]


def _find_open_pull_request(branch: str) -> str:
    """Return the link to the open pull request from this branch, if there is one.

    There is none when the same test is already in the main branch, because
    then the branch has nothing new to offer.
    """
    owner = TESTS_REPOSITORY.split("/")[0]
    url = f"{_tests_url()}/pulls?head={owner}:{branch}&state=open"
    pull_requests = _check(_send("GET", url, "TESTS_TOKEN"))
    if not pull_requests:
        raise GitHubError("the same test is already in the main branch")
    return pull_requests[0]["html_url"]


def _create_branch(branch: str) -> None:
    """Create the branch from the main branch; it is fine if it already exists."""
    url = f"{_tests_url()}/git/ref/heads/{TESTS_MAIN_BRANCH}"
    main_commit = _check(_send("GET", url, "TESTS_TOKEN"))["object"]["sha"]
    data = {"ref": f"refs/heads/{branch}", "sha": main_commit}
    response = _send("POST", f"{_tests_url()}/git/refs", "TESTS_TOKEN", data)
    if response.status_code != 422:  # 422 means that the branch exists
        _check(response)


def _put_file(branch: str, path: str, content: str, message: str) -> None:
    """Create the file in the branch, or replace it if it is already there."""
    url = f"{_tests_url()}/contents/{path}"
    data = {
        "message": message,
        "content": base64.b64encode(content.encode()).decode(),
        "branch": branch,
    }
    existing = _send("GET", f"{url}?ref={branch}", "TESTS_TOKEN")
    if existing.ok:
        data["sha"] = existing.json()["sha"]  # GitHub needs it to replace a file
    _check(_send("PUT", url, "TESTS_TOKEN", data))


def _tests_url() -> str:
    """The address of the test repository in the GitHub API."""
    return f"{API_URL}/repos/{TESTS_REPOSITORY}"


def _write(method: str, path: str, data: dict | None = None) -> None:
    """Send one change of an issue to GitHub."""
    url = f"{API_URL}/repos/{APP_REPOSITORY}/issues/{path}"
    _check(_send(method, url, "APP_TOKEN", data))


def _send(
    method: str, url: str, token_name: str, data: dict | None = None
) -> requests.Response:
    """Send one request to GitHub with the token of this name."""
    try:
        return requests.request(
            method, url, headers=_headers(token_name), json=data, timeout=30
        )
    except requests.RequestException as error:
        raise GitHubError("Cannot connect to GitHub.") from error


def _check(response: requests.Response) -> dict:
    """Stop if GitHub refused the request; otherwise return its answer."""
    if not response.ok:
        request = response.request
        address = str(request.url).removeprefix(API_URL)
        try:
            reason = response.json().get("message", "")
        except ValueError:  # the answer is not JSON
            reason = ""
        raise GitHubError(
            f"GitHub refused {request.method} {address}: "
            f"{response.status_code} {reason}"
        )
    if response.status_code == 204:  # an answer without content
        return {}
    return response.json()


def _headers(token_name: str) -> dict[str, str]:
    """Build the request headers with the token of this name, if there is one."""
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get(token_name)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers