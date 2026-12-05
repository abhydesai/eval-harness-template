"""Rules 27 and 28: the harness stands alone, and the example's two reads give their
counts with no network and no key."""

import ast
import tomllib
from pathlib import Path

from eval_harness.measurement_states import Outcome, ResponseState, SeedStatus
from eval_harness.render_read_report import render_read_report
from eval_harness.report_metric import CountAndShare
from eval_harness.run_read import ReadReport, run_read
from eval_harness.swap_points import ReadSettings
from example.answer_is_entailed import ENTAILMENT_THRESHOLD, answer_is_entailed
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

# The one task whose recorded answer is wrong: 440 dollars where it expects 44.
TASK_WITH_A_WRONG_ANSWER = "train-fare-in-dollars"


def pairs_a_person_judges_right() -> set[tuple[str, str]]:
    """Each task's expected answer with its own recorded answer, where that is right."""
    pairs = set()
    for task in TASKS:
        output = task.recorded_output
        answer = output.get("final_answer") if isinstance(output, dict) else None
        right = task.id != TASK_WITH_A_WRONG_ANSWER
        if right and task.expected_answer is not None and isinstance(answer, str):
            pairs.add((task.expected_answer, answer))
    return pairs


RIGHT_PAIRS = pairs_a_person_judges_right()


def judged_by_hand(expected_answer: str, given_answer: str) -> bool:
    """Stands in for the entailment model, which the tests do not load.

    It knows each pair, so an answer set against another task's expected answer is
    judged wrong, and the read's number changes.
    """
    return (expected_answer, given_answer) in RIGHT_PAIRS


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
    kinds = metric.response_failure_kinds
    assert {state for state, _kind in kinds} == {ERRORED, MALFORMED}
    assert list(kinds.values()) == [1, 1]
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


def test_an_answer_is_right_when_it_entails_the_expected_answer_at_the_threshold() -> (
    None
):
    scores = {
        ("says more", "expected"): 0.9,
        ("expected", "says more"): 0.1,
        ("at the threshold", "expected"): ENTAILMENT_THRESHOLD,
        ("something else", "expected"): 0.2,
    }
    answer_matches = answer_is_entailed(
        lambda premise, hypothesis: scores[premise, hypothesis]
    )

    # The agent's answer is the premise and the expected answer the hypothesis.
    assert answer_matches("expected", "says more")
    assert not answer_matches("says more", "expected")
    assert answer_matches("expected", "at the threshold")
    assert not answer_matches("expected", "something else")


def test_the_text_of_a_report_gives_a_number_only_to_an_evaluable_metric() -> None:
    evaluable = run_read(
        tool_call_accuracy_eval(TASKS), replay_recorded_outputs(TASKS), SETTINGS
    )
    # With no task, a read cannot be planned, so the Ineligible read keeps the tasks
    # and replays nothing the readers can find.
    ineligible = run_read(tool_call_accuracy_eval(TASKS), lambda seed: None, SETTINGS)

    evaluable_text = render_read_report(evaluable)
    ineligible_text = render_read_report(ineligible)

    assert "Outcome: Evaluable" in evaluable_text
    assert "Number: 0.667" in evaluable_text
    assert "Against its target: below the target of 0.8" in evaluable_text
    assert "Outcome: Ineligible" in ineligible_text
    assert "Number" not in ineligible_text
    assert "Against its target" not in ineligible_text
