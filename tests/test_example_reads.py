"""Rules 27 and 28: the harness stands alone, and the example's two reads give their
counts with no network and no key."""

import ast
import tomllib
from pathlib import Path

from eval_harness.measurement_states import Outcome, ResponseState, SeedStatus
from eval_harness.report_metric import CountAndShare
from eval_harness.run_read import ReadReport, run_read
from eval_harness.swap_points import ReadSettings
from example.end_result_correctness_eval import end_result_correctness_eval
from example.recorded_agent import load_agent_tasks, replay_recorded_outputs
from example.tool_call_accuracy_eval import tool_call_accuracy_eval

REPO = Path(__file__).parent.parent

ERRORED = ResponseState.ERRORED
MALFORMED = ResponseState.MALFORMED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
TASKS = load_agent_tasks()

# The one recorded answer that is wrong: 440 dollars where the task expects 44.
WRONG_ANSWER = "The train from Lisbon to Porto costs 440 dollars."


def judged_by_hand(expected_answer: str, given_answer: str) -> bool:
    """Stands in for the check of an answer, which is a function the eval is given."""
    return given_answer != WRONG_ANSWER


def test_no_module_of_the_harness_imports_the_example() -> None:
    for module in (REPO / "eval_harness").glob("*.py"):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            imported = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom):
                imported = [node.module or ""]
            assert not any(name.split(".")[0] == "example" for name in imported), module


def test_the_project_lists_no_package_that_the_harness_needs_at_run_time() -> None:
    with (REPO / "pyproject.toml").open("rb") as file:
        project = tomllib.load(file)

    assert project["project"]["dependencies"] == []
    assert "optional-dependencies" not in project["project"]


def test_the_tool_call_read_gives_the_counts_worked_out_by_hand() -> None:
    report = run_read(
        tool_call_accuracy_eval(TASKS), replay_recorded_outputs(TASKS), SETTINGS
    )

    # Of the eight tasks, a tool reported an error in one and a call cannot be read in
    # another. Of the other six, two have calls that do not match: a wrong parameter,
    # and a call that was not needed.
    metric = report.metric_reports[0]
    assert metric.outcome is Outcome.EVALUABLE
    assert metric.number == 4 / 6
    assert metric.against_target == "below the target of 0.8"
    assert (metric.completeness, metric.planned_count, metric.complete_count) == (
        0.75,
        8,
        6,
    )
    assert metric.complete_with_none_succeeded_count == 0
    assert metric.degraded == CountAndShare(count=2, share=0.25)
    assert metric.absent == CountAndShare(count=0, share=0.0)
    assert metric.response_failures == {
        ERRORED: 1,
        MALFORMED: 1,
        NOT_RETURNED: 0,
        NOT_REACHED: 0,
    }
    assert set(metric.response_failure_kinds.values()) == {1}
    assert_seven_seeds_completed(report)


def test_the_end_result_read_gives_the_counts_worked_out_by_hand() -> None:
    evaluation = end_result_correctness_eval(TASKS, judged_by_hand)

    report = run_read(evaluation, replay_recorded_outputs(TASKS), SETTINGS)

    # The task whose tool reported an error has no answer, and the agent did not
    # finish it. Of the other seven, one answer is wrong, and one task expects no
    # answer and got none, which is right.
    metric = report.metric_reports[0]
    assert metric.outcome is Outcome.EVALUABLE
    assert metric.number == 6 / 7
    assert metric.against_target == "at or above the target of 0.8"
    assert (metric.completeness, metric.planned_count, metric.complete_count) == (
        0.875,
        8,
        7,
    )
    assert metric.complete_with_none_succeeded_count == 1
    assert metric.degraded == CountAndShare(count=0, share=0.0)
    assert metric.absent == CountAndShare(count=1, share=0.125)
    assert metric.response_failures == {
        ERRORED: 0,
        MALFORMED: 0,
        NOT_RETURNED: 0,
        NOT_REACHED: 1,
    }
    assert metric.response_failure_kinds == {}
    assert_seven_seeds_completed(report)


def assert_seven_seeds_completed(report: ReadReport) -> None:
    assert report.seed_status_counts == {
        SeedStatus.NOT_STARTED: 0,
        SeedStatus.STARTED_NOT_COMPLETED: 1,
        SeedStatus.COMPLETED: 7,
    }
