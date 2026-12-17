"""The agent that goes through the shop and writes a Playwright test."""

import json

from playwright.sync_api import Page

from issue_tester.analyst import Plan
from issue_tester.browser_tools import do_action, open_browser
from issue_tester.config import (
    GENERATED_TESTS,
    MAX_ACTIONS,
    MAX_COST,
    RESET_PATH,
    TESTS_FOLDER,
)
from issue_tester.github_client import Issue
from issue_tester.llm_client import chat
from issue_tester.shop import running_shop

INSTRUCTIONS = """\
You are a QA automation engineer. Turn a test plan into one Playwright test.

First go through the plan in the browser with the tool "browser", to learn the real
names of buttons and fields. Start by opening "/". Then send the test with the tool
"submit_test".

Rules for the test:
- Find elements with getByRole, getByLabel or getByText, with the exact names you saw
  on the page.
- Use expect only for the expected result from the plan. If the page shows something
  else, keep the expected result from the plan.
- Do not skip the test and do not use fixed waiting times.
"""

# The two tools, described in the form that the model understands
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "browser",
            "description": "Do one action in the browser and see the page after it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["open", "click", "fill", "select"],
                    },
                    "role": {
                        "type": "string",
                        "description": "Role of the element, e.g. button.",
                    },
                    "name": {
                        "type": "string",
                        "description": "Exact name of the element.",
                    },
                    "value": {
                        "type": "string",
                        "description": "Path to open, text to fill, option to select.",
                    },
                },
                "required": ["action", "role", "name", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_test",
            "description": "Send the finished test.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "TypeScript lines inside the test function, "
                        "from page.goto to the last expect. "
                        "No imports and no test().",
                    },
                },
                "required": ["code"],
            },
        },
    },
]

# Our code adds this around the lines of the agent, so it cannot forget the reset
TEST_FILE = """\
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ request }) => {
  const res = await request.post('<RESET_PATH>');
  expect(res.ok(), `reset failed with status ${res.status()}`).toBeTruthy();
});

test(<TITLE>, async ({ page }) => {
<CODE>
});
"""


class GeneratorError(Exception):
    """The agent did not finish the test."""


class GeneratorAgent:
    """Holds the conversation with the model and what it has used so far."""

    def __init__(self, page: Page) -> None:
        """Start a new conversation over one browser page."""
        self.actions = 0
        self.tokens = 0
        self.cost = 0.0
        self._page = page
        self._messages = [{"role": "system", "content": INSTRUCTIONS}]

    def write_test(self, plan: Plan) -> str:
        """Let the agent use the shop until it sends the test."""
        self._messages.append({"role": "user", "content": plan.as_text()})
        code = ""
        while not code:
            self._check_limits()
            code = self._next_turn()
        return code

    def _next_turn(self) -> str:
        """Ask the model what to do and do it; return the test if it sent one."""
        answer = chat(self._messages, TOOLS)
        self.tokens += answer.tokens
        self.cost += answer.cost
        self._messages.append(answer.message)

        calls = answer.message.get("tool_calls")
        if calls:
            return self._do_calls(calls)
        self.actions += 1  # a turn without a tool also counts
        self._messages.append({"role": "user", "content": "Use one of the tools."})
        return ""

    def _do_calls(self, calls: list[dict]) -> str:
        """Do everything the model asked for and write the results to the chat."""
        code = ""
        for call in calls:
            arguments = _read_arguments(call)
            if call["function"]["name"] == "submit_test":
                code = arguments.get("code", "")
                result = "The test was received."
            else:
                result = self._use_browser(arguments)
            self._messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": result}
            )
        return code

    def _use_browser(self, arguments: dict) -> str:
        """Do one action in the browser and show it in the terminal."""
        self.actions += 1
        action = arguments.get("action", "")
        role = arguments.get("role", "")
        name = arguments.get("name", "")
        value = arguments.get("value", "")
        print(f"  {self.actions}. {action} {role} {name!r} {value!r}")
        return do_action(self._page, action, role, name, value)

    def _check_limits(self) -> None:
        """Stop an agent that cannot finish."""
        if self.actions >= MAX_ACTIONS:
            raise GeneratorError(f"The agent used all {MAX_ACTIONS} actions.")
        if self.cost >= MAX_COST:
            raise GeneratorError(f"The agent used the limit of ${MAX_COST}.")


def _read_arguments(call: dict) -> dict:
    """Read what the model wants to give to the tool."""
    try:
        return json.loads(call["function"]["arguments"])
    except json.JSONDecodeError as error:
        raise GeneratorError("The agent used a tool in a wrong way.") from error


def generate_test(issue: Issue, plan: Plan, version: str) -> str:
    """Write the test on a running version of the shop; return its path."""
    print(f"The agent is using shop {version}:")
    with running_shop(version), open_browser() as page:
        agent = GeneratorAgent(page)
        code = agent.write_test(plan)
    print(f"Actions: {agent.actions}, tokens: {agent.tokens}, cost: ${agent.cost:.5f}")
    return save_test(issue, code)


def save_test(issue: Issue, code: str) -> str:
    """Put the lines of the agent into a test file and save it."""
    content = TEST_FILE.replace("<RESET_PATH>", RESET_PATH)
    content = content.replace("<TITLE>", json.dumps(issue.title))
    content = content.replace("<CODE>", code)

    test_file = f"{GENERATED_TESTS}/issue-{issue.number}.spec.ts"
    path = TESTS_FOLDER / test_file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return test_file