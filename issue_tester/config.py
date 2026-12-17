"""Settings of the target application. Another application needs another file."""

from pathlib import Path

# Where the target application and its issues are on GitHub
APP_REPOSITORY = "Ronikras/demo-shop"

# Each version of the application is one branch of its repository for pilot case
BRANCHES = {
    "1.1": "bugs-a",
    "1.2": "bugs-b",
    "1.3": "bugs-mix",
    "1.4": "bugs-all",
    "1.5": "bugs-tuning",
    "2.0": "main",
}

# How the application runs in Docker
APP_PORT = 3000
APP_URL = f"http://localhost:{APP_PORT}"
APP_ENVIRONMENT = "ENABLE_TEST_RESET=1"
START_TIMEOUT_SECONDS = 60

# Where the Playwright tests are: the folder next to this project
TESTS_FOLDER = Path(__file__).parents[2] / "demo-shop-tests"

# How many times the test runs on one version, to find flaky tests
RUNS_PER_VERSION = 3

# The language model, by its name on OpenRouter
MODEL = "openai/gpt-6-luna"