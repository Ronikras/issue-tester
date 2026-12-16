"""Settings of the target application. Another application needs another file."""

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