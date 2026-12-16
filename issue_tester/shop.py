"""Starting and stopping one version of the target application in Docker."""

import subprocess
import time
from collections.abc import Generator
from contextlib import contextmanager

import requests

from issue_tester.config import (
    APP_ENVIRONMENT,
    APP_PORT,
    APP_REPOSITORY,
    APP_URL,
    BRANCHES,
    START_TIMEOUT_SECONDS,
)

REPOSITORY_URL = f"https://github.com/{APP_REPOSITORY}.git"
CONTAINER_NAME = "demo-shop-under-test"


class ShopError(Exception):
    """The shop could not be started."""


@contextmanager
def running_shop(version: str) -> Generator[str]:
    """Keep one version of the shop running inside a `with` block."""
    if version not in BRANCHES:
        raise ShopError(f"Version {version} is unknown.")
    image = f"demo-shop:{version}"

    _run_docker("build", "-t", image, f"{REPOSITORY_URL}#{BRANCHES[version]}")
    _remove_container()  # a previous run may have left one behind
    try:
        _start_container(image)
        _wait_until_ready()
        yield APP_URL
    finally:
        _remove_container()


def _start_container(image: str) -> None:
    """Start the shop in the background."""
    _run_docker(
        "run",
        "--detach",
        "--name", CONTAINER_NAME,
        "-p", f"{APP_PORT}:{APP_PORT}",
        "-e", APP_ENVIRONMENT,
        image,
    )


def _wait_until_ready() -> None:
    """Ask the shop every second until it answers."""
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        try:
            if requests.get(APP_URL, timeout=5).ok:
                return
        except requests.RequestException:
            pass  # the shop is still starting
        time.sleep(1)
    raise ShopError(f"The shop did not start in {START_TIMEOUT_SECONDS} seconds.")


def _remove_container() -> None:
    """Stop and delete the container; it is fine if there is none."""
    subprocess.run(
        ["docker", "rm", "--force", CONTAINER_NAME],
        capture_output=True,
        check=False,
    )


def _run_docker(*arguments: str) -> None:
    """Run one docker command and report its error message if it fails."""
    try:
        result = subprocess.run(
            ["docker", *arguments], capture_output=True, text=True, check=False
        )
    except FileNotFoundError as error:
        raise ShopError("Docker is not installed.") from error
    if result.returncode != 0:
        raise ShopError(f"docker {arguments[0]} failed:\n{result.stderr.strip()}")