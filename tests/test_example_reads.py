"""Rules 27 and 28: the harness stands alone, and the example's six reads give their
counts with no network and no key."""

import ast
import re
import tomllib
from pathlib import Path

import pytest

from eval_harness.gate_read import gate_read
from eval_harness.measurement_states import CaseStatus, Outcome, ResponseState
from eval_harness.render_read_report import render_read_report
from eval_harness.report_metric import CountAndShare
from eval_harness.run_read import ReadReport, run_read
from eval_harness.save_read_report import read_report_from_json, read_report_to_json
from eval_harness.swap_points import ReadSettings
from example.__main__ import main
from example.answer_is_entailed import ENTAILMENT_THRESHOLD, answer_is_entailed
from example.end_result_correctness_eval import end_result_correctness_eval
from example.recorded_agent import AgentTask, load_agent_tasks, replay_recorded_outputs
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


def test_an_install_of_the_project_holds_the_harness_alone() -> None:
    with (REPO / "pyproject.toml").open("rb") as file:
        project = tomllib.load(file)

    wheel = project["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert wheel["packages"] == ["eval_harness"]
    # The marker that tells a type checker in the installing project to read the types.
    assert (REPO / "eval_harness" / "py.typed").is_file()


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
    # The scores name the two tasks whose calls do not match.
    assert len(metric.scores) == 6
    assert {id for id, score in metric.scores.items() if score == 0.0} == {
        "train-fare-in-dollars, run 1",
        "two-hundred-euros-in-pounds, run 1",
    }
    # A wrong parameter in one, and a call that was not needed in the other.
    assert metric.score_reasons == {
        "train-fare-in-dollars, run 1": "a call differs from the expected one",
        "two-hundred-euros-in-pounds, run 1": "2 calls made, 1 expected",
    }
    assert_seven_cases_completed(report)


def test_the_tool_call_read_gives_each_tool_the_counts_worked_out_by_hand() -> None:
    report = run_read(
        tool_call_accuracy_eval(TASKS), replay_recorded_outputs(TASKS), SETTINGS
    )

    # Each tool's metric plans the tasks that expect the tool. The weather tool loses
    # the task where it reported an error, and the calendar tool the task whose call
    # cannot be read. One of the two currency conversions has a wrong parameter.
    by_tool = {
        metric.metric_name: (
            metric.outcome,
            metric.planned_count,
            metric.complete_count,
            metric.number,
            metric.against_target,
        )
        for metric in report.metric_reports
        if metric.metric_name.startswith("calls to ")
    }
    assert by_tool == {
        "calls to get_weather that match": (Outcome.EVALUABLE, 3, 2, 1.0, None),
        "calls to find_calendar_event that match": (Outcome.EVALUABLE, 2, 1, 1.0, None),
        "calls to find_train_fare that match": (Outcome.EVALUABLE, 1, 1, 1.0, None),
        "calls to convert_currency that match": (Outcome.EVALUABLE, 2, 2, 0.5, None),
    }
    # A tool's metric keeps the reason too. The other conversion has a call to another
    # tool that was not needed, which this metric leaves out, so it has no reason.
    (currency,) = (
        metric
        for metric in report.metric_reports
        if metric.metric_name == "calls to convert_currency that match"
    )
    assert currency.score_reasons == {
        "train-fare-in-dollars, run 1": "a call differs from the expected one"
    }


def test_a_tools_metric_reads_only_its_own_calls_in_the_tasks_that_expect_it() -> None:
    search = {"tool": "search", "parameters": {"query": "trains"}}
    wrong_search = {"tool": "search", "parameters": {"query": "planes"}}
    book = {"tool": "book", "parameters": {"seat": 1}}
    tasks = (
        made_up_task("both tools", expected=(search, book), made=[wrong_search, book]),
        made_up_task("search only", expected=(search,), made=[search]),
        # A call to a tool the task does not expect is outside that tool's metric.
        made_up_task("no tool", expected=(), made=[book]),
    )

    report = run_read(
        tool_call_accuracy_eval(tasks), replay_recorded_outputs(tasks), SETTINGS
    )

    numbers = {
        metric.metric_name: (metric.planned_count, metric.number)
        for metric in report.metric_reports
        if metric.metric_name.startswith("calls to ")
    }
    assert numbers == {
        "calls to search that match": (2, 0.5),
        "calls to book that match": (1, 1.0),
    }


def test_an_agent_that_finished_and_reported_no_tool_calls_made_none() -> None:
    search = {"tool": "search", "parameters": {"query": "trains"}}
    finished_with_no_calls = {"final_answer": "an answer", "finished": True}
    # Five tasks, the number of Complete observations the first metric's bar asks for.
    expected_of_each: dict[str, tuple[object, ...]] = {
        f"expects none {number}": () for number in range(1, 5)
    }
    expected_of_each["expects one"] = (search,)
    tasks = tuple(
        AgentTask(task_id, "a question", expected, None, finished_with_no_calls)
        for task_id, expected in expected_of_each.items()
    )

    report = run_read(
        tool_call_accuracy_eval(tasks), replay_recorded_outputs(tasks), SETTINGS
    )

    # No call where none is expected is a match, and where one is expected it is not.
    for metric in report.metric_reports:
        assert metric.score_reasons == {"expects one, run 1": "0 calls made, 1 expected"}
    assert report.metric_reports[0].number == 4 / 5


def made_up_task(
    task_id: str, expected: tuple[object, ...], made: list[object]
) -> AgentTask:
    return AgentTask(
        id=task_id,
        question="a question",
        expected_tool_calls=expected,
        expected_answer=None,
        recorded_output={"tool_calls": made, "final_answer": None, "finished": True},
    )


def test_the_end_result_read_gives_the_counts_worked_out_by_hand() -> None:
    evaluation = end_result_correctness_eval(TASKS, judged_by_hand)

    report = run_read(evaluation, replay_recorded_outputs(TASKS), SETTINGS)

    # The task whose tool reported an error has no answer, and the agent did not
    # finish it. Of the other seven, one answer is wrong, and one task expects no
    # answer and got none, which is right.
    metric = report.metric_reports[0]
    assert metric.outcome is Outcome.EVALUABLE
    assert metric.number == 6 / 7
    assert metric.score_reasons == {
        "train-fare-in-dollars, run 1": "the answer does not give the expected answer"
    }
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
    assert_seven_cases_completed(report)


def test_a_missing_answer_and_an_answer_not_expected_are_wrong_with_their_reasons() -> (
    None
):
    def never_asked(expected_answer: str, given_answer: str) -> bool:
        raise AssertionError("the answers are not compared when one of them is missing")

    # Three tasks that expect no answer and got none make five Complete observations,
    # the number the bar asks for.
    answers: dict[str, tuple[str | None, str | None]] = {
        f"none and none {number}": (None, None) for number in range(1, 4)
    }
    answers["expected and missing"] = ("an answer", None)
    answers["given and not expected"] = (None, "an answer")
    tasks = tuple(
        AgentTask(
            id=task_id,
            question="a question",
            expected_tool_calls=(),
            expected_answer=expected,
            recorded_output={"tool_calls": [], "final_answer": given, "finished": True},
        )
        for task_id, (expected, given) in answers.items()
    )

    report = run_read(
        end_result_correctness_eval(tasks, never_asked),
        replay_recorded_outputs(tasks),
        SETTINGS,
    )

    metric = report.metric_reports[0]
    assert metric.number == 3 / 5
    assert metric.score_reasons == {
        "expected and missing, run 1": "no answer where one is expected",
        "given and not expected, run 1": "an answer where none is expected",
    }


def assert_seven_cases_completed(report: ReadReport) -> None:
    assert report.case_status_counts == {
        CaseStatus.NOT_STARTED: 0,
        CaseStatus.STARTED_NOT_COMPLETED: 1,
        CaseStatus.COMPLETED: 7,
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
    ineligible = run_read(tool_call_accuracy_eval(TASKS), lambda case: None, SETTINGS)

    evaluable_text = render_read_report(evaluable)
    ineligible_text = render_read_report(ineligible)

    assert "Outcome: Evaluable" in evaluable_text
    assert "Number: 0.667" in evaluable_text
    assert "Against its target: below the target of 0.8" in evaluable_text
    # The case, its score and its reason, and not the indentation or the number of
    # decimal places. A score of 1 has no reason after it.
    assert re.search(
        r"train-fare-in-dollars, run 1: 0(\.0+)?, a call differs from the expected one$",
        evaluable_text,
        re.MULTILINE,
    )
    assert re.search(r"weather-in-lisbon, run 1: 1(\.0+)?$", evaluable_text, re.MULTILINE)
    assert "Score of each" not in ineligible_text
    assert "Outcome: Ineligible" in ineligible_text
    assert "Number" not in ineligible_text
    assert "Against its target" not in ineligible_text


def test_both_reads_of_the_example_are_saved_and_read_back_unchanged() -> None:
    # The values the example's readers give are JSON values, so a read can be saved.
    for evaluation in (
        tool_call_accuracy_eval(TASKS),
        end_result_correctness_eval(TASKS, judged_by_hand),
    ):
        report = run_read(evaluation, replay_recorded_outputs(TASKS), SETTINGS)

        assert read_report_from_json(read_report_to_json(report)) == report


def test_the_gate_fails_the_tool_call_read_and_passes_the_end_result_read() -> None:
    tool_calls = run_read(
        tool_call_accuracy_eval(TASKS), replay_recorded_outputs(TASKS), SETTINGS
    )
    end_results = run_read(
        end_result_correctness_eval(TASKS, judged_by_hand),
        replay_recorded_outputs(TASKS),
        SETTINGS,
    )

    # The tools' own metrics have no bar, so only the metric over all the tasks fails.
    assert gate_read(tool_calls).reasons == (
        "tool calls that match: below the target of 0.8",
    )
    assert gate_read(end_results).passed


def test_the_entry_module_prints_the_gate_and_ends_with_exit_code_1(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Two stand-ins that differ, so a read given the other judge changes the gate. The
    # answer judge knows the tasks' pairs only, so it calls every labelled answer pair
    # wrong. The sentence judge says yes to everything: the citation support read
    # meets its bar, and the read of that judge misses on the pairs labelled no.
    with pytest.raises(SystemExit) as ended:
        main(judged_by_hand, lambda passages, sentence: True)

    assert ended.value.code == 1
    printed = capsys.readouterr().out
    assert "\nEval: judge agreement with a person\n" in printed
    assert "\nEval: citation support\n" in printed
    # The sixth read has no bar, so it prints its report and adds no reason below.
    assert "\nEval: task success\n" in printed
    support_judge = "support judge agreement with a person"
    assert printed.endswith(
        "Gate: fail\n"
        "  tool call accuracy, tool calls that match: below the target of 0.8\n"
        "  judge agreement with a person, true positive rate: below the target of 0.8\n"
        "  judge agreement with a person, Cohen's kappa: below the target of 0.6\n"
        f"  {support_judge}, true negative rate: below the target of 0.8\n"
        f"  {support_judge}, Cohen's kappa: below the target of 0.6\n"
    )
