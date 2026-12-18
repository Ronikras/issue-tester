"""Settings. To test another application, change this file."""

from pathlib import Path

# Where the application and its issues are on GitHub
APP_REPOSITORY = "Ronikras/demo-shop"

# The labels that show the status of a retest; an issue has at most one of them
STATUS_LABELS = (
    "retest-running",
    "needs-info",
    "fix-verified",
    "probable-defect",
    "bug-not-reproduced",
    "partially-reproduced",
    "flaky",
    "retest-inconclusive",
)

# Each version of the application is one branch of its repository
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
RESET_PATH = "/api/test/reset"  # puts the data back before every test

# Where the tests are on GitHub; new tests reach the main branch only by a pull request
TESTS_REPOSITORY = "Ronikras/demo-shop-tests"
TESTS_MAIN_BRANCH = "main"

# Where the Playwright tests are: the folder next to this project
TESTS_FOLDER = Path(__file__).parents[2] / "demo-shop-tests"
GENERATED_TESTS = "tests/generated"

# How many times the test runs on one version, to find flaky tests
RUNS_PER_VERSION = 3

# The language model, by its name on OpenRouter
MODEL = "openai/gpt-6-luna"

# Limits of the agent for one issue
MAX_ACTIONS = 40
MAX_COST = 0.10  # in US dollars
MAX_REPAIRS = 3

# Names of the keys that only our program may see
SECRETS = ("OPENROUTER_API_KEY", "GITHUB_TOKEN", "APP_TOKEN", "TESTS_TOKEN")