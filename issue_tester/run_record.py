"""The run record: what happened in one run, saved as a JSON file."""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from issue_tester.analyst import Plan
from issue_tester.config import MODEL
from issue_tester.generator import GeneratedTest
from issue_tester.reporter import VersionResult

RUNS_FOLDER = Path(__file__).parents[1] / "runs"


def _now() -> str:
    """The current time, e.g. 2026-12-18T15:02:11."""
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class RunRecord:
    """Everything one run did; parts that did not happen stay empty."""

    issue: int
    mode: str  # "normal" or "evaluation"
    fixed_version: str
    model: str = MODEL
    started: str = field(default_factory=_now)
    duration_seconds: float = 0.0
    test_file: str = ""  # the test that ran on the versions
    plan: dict = field(default_factory=dict)
    test: dict = field(default_factory=dict)  # only if the agent wrote the test
    results: list[dict] = field(default_factory=list)
    verdict: str = ""
    pull_request: str = ""
    report: str = ""
    error: str = ""

    def add_plan(self, plan: Plan) -> None:
        """Record what the analyst found and planned."""
        self.plan = asdict(plan)

    def add_test(self, test: GeneratedTest) -> None:
        """Record the test the agent wrote and what it cost."""
        self.test = asdict(test)

    def add_results(self, results: list[VersionResult]) -> None:
        """Record the runs of the test on every version."""
        self.results = []
        for result in results:
            entry = asdict(result)
            entry["statuses"] = [status.value for status in result.statuses]
            self.results.append(entry)

    def save(self) -> Path:
        """Write the record to runs/issue-<number>-<time>.json."""
        duration = datetime.now() - datetime.fromisoformat(self.started)
        self.duration_seconds = round(duration.total_seconds(), 1)

        RUNS_FOLDER.mkdir(exist_ok=True)
        moment = self.started.replace(":", "").replace("-", "")
        name = f"issue-{self.issue}-{moment}"
        path = RUNS_FOLDER / f"{name}.json"
        number = 2
        while path.exists():  # never overwrite an earlier record
            path = RUNS_FOLDER / f"{name}-{number}.json"
            number += 1
        text = json.dumps(asdict(self), indent=2, ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        return path