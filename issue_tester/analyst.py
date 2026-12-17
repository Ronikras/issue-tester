"""The issue analyst: turns a bug report into a plan for one test."""

from dataclasses import dataclass

from issue_tester.github_client import Issue
from issue_tester.llm_client import ask

INSTRUCTIONS = """\
You are a QA analyst. Read a bug report and prepare a plan for one automated test.

1. List the missing parts of the report: "steps to reproduce", "expected result",
   "actual result". A part is missing only if it is empty or so vague that
   a tester could not follow it. Missing test data does not make it missing.
2. Write the steps a user takes in the browser, one action per step.
   Start from a logged-out user with an empty state: add the steps that log in
   and prepare everything the report expects, e.g. a product in the cart.
   Write exact values from the report: user names, passwords, products, codes.
   If the report leaves a value open, e.g. an address, do not invent it:
   write "any valid address". It is chosen later, when the page is visible.
3. Write the expected result: what the page shows when the bug is fixed.

Use only information from the report. If a part is missing, infer it from the rest
of the report and still list it as missing.
"""

# The form in which the model has to answer
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "missing": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": ["steps to reproduce", "expected result", "actual result"],
            },
        },
        "steps": {"type": "array", "items": {"type": "string"}},
        "expected_result": {"type": "string"},
    },
    "required": ["missing", "steps", "expected_result"],
    "additionalProperties": False,
}


@dataclass
class Plan:
    """What the test has to do, and what was missing in the issue."""

    missing: list[str]
    steps: list[str]
    expected_result: str
    tokens: int
    cost: float

    def as_text(self) -> str:
        """Write the steps and the expected result for a reader or the agent."""
        lines = ["Steps:"]
        for number, step in enumerate(self.steps, start=1):
            lines.append(f"  {number}. {step}")
        lines.append(f"Expected result: {self.expected_result}")
        return "\n".join(lines)


def analyse(issue: Issue) -> Plan:
    """Ask the model to read the issue and prepare the plan."""
    answer = ask(INSTRUCTIONS, f"# {issue.title}\n\n{issue.body}", PLAN_SCHEMA)
    return Plan(
        missing=answer.data["missing"],
        steps=answer.data["steps"],
        expected_result=answer.data["expected_result"],
        tokens=answer.tokens,
        cost=answer.cost,
    )