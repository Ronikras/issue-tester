"""The agent that goes through the shop and writes a Playwright test."""

import json
import textwrap
from dataclasses import dataclass

from playwright.sync_api import Page

from issue_tester.analyst import Plan
from issue_tester.browser_tools import do_action, open_browser
from issue_tester.config import (
    GENERATED_TESTS,
    MAX_ACTIONS,
    MAX_COST,
    MAX_REPAIRS,
    RESET_PATH,
    TESTS_FOLDER,
)
from issue_tester.github_client import Issue
from issue_tester.llm_client import chat
from issue_tester.playwright_runner import RunResult, Status, run_test
from issue_tester.shop import running_shop

INSTRUCTIONS = """\
You are a QA automation engineer. Turn a test plan into one Playwright test.

First go through the plan in the browser with the tool "browser", to learn the real
names of buttons and fields. Start by opening "/". Then send the test with the tool
"submit_test".

Rules for the test:
- Find elements with getByRole, getByLabel or getByText, with the exact names you saw
  on the page.
- Before the checks, make sure the page where the result appears is open,
  e.g. expect its heading. Apart from that, use expect only for the expected
  result from the plan. If the page shows something else, keep the expected
  result from the plan.
- For short texts like prices, use getByText with { exact: true }.
- Do not skip the test and do not use fixed waiting times.
"""

REPAIR_REQUEST = """\
The test does not work yet:

{problem}

Use the browser to find the reason and send the whole repaired test. The shop was
reset, so start again from "/" as a logged-out user. Do not change the lines with
expect.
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


@dataclass
class GeneratedTest:
    """The test the agent wrote, and what writing it cost."""

    path: str
    code: str
    actions: int
    repairs: int
    tokens: int
    cost: float


class GeneratorError(Exception):
    """The agent did not finish the test."""


class GeneratorAgent:
    """Holds the conversation with the model and what it has used so far."""

    def __init__(self, page: Page) -> None:
        """Start a new conversation over one browser page."""
        self.actions = 0
        self.repairs = 0
        self.tokens = 0
        self.cost = 0.0
        self._page = page
        self._messages = [{"role": "system", "content": INSTRUCTIONS}]

    def write_test(self, plan: Plan) -> str:
        """Give the agent the plan and let it write the test."""
        self._messages.append({"role": "user", "content": plan.as_text()})
        return self._work_until_test()

    def repair_test(self, problem: str) -> str:
        """Tell the agent what is wrong and let it send a better test."""
        self.repairs += 1
        request = REPAIR_REQUEST.format(problem=problem)
        self._messages.append({"role": "user", "content": request})
        return self._work_until_test()

    def _work_until_test(self) -> str:
        """Repeat the turns of the agent until it sends a test."""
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
        if action == "open":
            print(f"  {self.actions}. open {value}")
        elif value:
            print(f'  {self.actions}. {action} {role} "{name}" with "{value}"')
        else:
            print(f'  {self.actions}. {action} {role} "{name}"')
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


def generate_test(issue: Issue, plan: Plan, version: str) -> GeneratedTest:
    """Write a test that works on this version of the shop."""
    print(f"The agent is using shop {version}:")
    with running_shop(version), open_browser() as page:
        agent = GeneratorAgent(page)
        code = agent.write_test(plan)
        code = repair_until_works(agent, issue, code)
    print(
        f"Actions: {agent.actions}, repairs: {agent.repairs}, "
        f"tokens: {agent.tokens}, cost: ${agent.cost:.5f}"
    )
    return GeneratedTest(
        path=save_test(issue, code),
        code=code,
        actions=agent.actions,
        repairs=agent.repairs,
        tokens=agent.tokens,
        cost=agent.cost,
    )


def repair_until_works(agent: GeneratorAgent, issue: Issue, code: str) -> str:
    """Run the test and let the agent repair it while it breaks."""
    result = try_test(issue, code)
    while result.status is Status.TEST_ERROR:
        if agent.repairs == MAX_REPAIRS:
            raise GeneratorError(f"The test still breaks: {result.message}")
        print(f"  The test broke: {result.message}")
        repaired = agent.repair_test(result.details)
        if find_checks(code) and find_checks(repaired) != find_checks(code):
            problem = "You changed the lines with expect. Keep the original ones."
            result = RunResult(Status.TEST_ERROR, problem, problem)
        else:
            code = repaired
            result = try_test(issue, code)
    return code


def try_test(issue: Issue, code: str) -> RunResult:
    """Run the test once; a test without any check is not a test."""
    if not find_checks(code):
        problem = "The test has no expect."
        return RunResult(Status.TEST_ERROR, problem, problem)
    return run_test(save_test(issue, code))


def find_checks(code: str) -> list[str]:
    """Find the commands with expect, written without line breaks."""
    checks = []
    for command in code.split(";"):
        if "expect" in command:
            checks.append(" ".join(command.split()))
    return checks


def save_test(issue: Issue, code: str) -> str:
    """Put the lines of the agent into a test file and save it."""
    indented = textwrap.indent(textwrap.dedent(code).strip(), "  ")
    content = TEST_FILE.replace("<RESET_PATH>", RESET_PATH)
    content = content.replace("<TITLE>", json.dumps(issue.title))
    content = content.replace("<CODE>", indented)

    test_file = f"{GENERATED_TESTS}/issue-{issue.number}.spec.ts"
    path = TESTS_FOLDER / test_file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return test_file