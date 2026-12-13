"""Rule 34: a read report saved as JSON text reads back as the report that was saved."""

import json
from itertools import count
from types import MappingProxyType

import pytest

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    DidNotComeBack,
    Direction,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    ReportedError,
    ResponseSpec,
    Score,
    WrongShape,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import (
    CaseStatus,
    Observation,
    Response,
    ResponseAddress,
    ResponseState,
)
from eval_harness.run_read import ReadReport, run_read
from eval_harness.save_read_report import (
    FORMAT,
    read_report_from_json,
    read_report_to_json,
)
from eval_harness.swap_points import ReadSettings

# Long enough for a call that returns at once, on a busy machine.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)

# What the made-up system returns for each case: a finding, or an error it raises.
ANSWERS: dict[str, Finding | Exception] = {
    "right": Here({"words": ["yes"], "sure": True, "weight": 0.5}),
    "also right": Here({"words": ["yes", "yes"], "sure": False, "weight": None}),
    "wrong": Here({"words": [], "sure": True, "weight": 2}),
    "refused": ReportedError("the system refused"),
    "unreadable": WrongShape("not a dict"),
    "raises": RuntimeError("down"),
    "lost": DidNotComeBack("lost on the way"),
    "left out": NotHere(),
    "never sent": Here({"words": ["yes"], "sure": True, "weight": 1}),
}


def answer_of(case: Case) -> object:
    answer = ANSWERS[case.id]
    if isinstance(answer, Exception):
        raise answer
    return case.id


def finding_of(returned: object) -> Finding:
    """The made-up system returns a case's id, and the finding is in the table."""
    finding = ANSWERS[str(returned)]
    assert not isinstance(finding, Exception)
    return finding


def said_yes(complete_observation: Observation) -> Score:
    (response,) = complete_observation.responses.values()
    # The value of a response the system left out is none.
    if not isinstance(response.value, dict):
        return Score(0.0, "no answer")
    if "yes" in response.value["words"]:
        return Score(1.0)
    return Score(0.0, "the answer has no yes")


def read_with_every_state() -> ReadReport:
    """A read whose report has scores, reasons, a bar and each kind of failure."""
    asked = count()
    answer = "answer"
    evaluation = Eval(
        name="says yes",
        cases=tuple(Case(case_id, input=None) for case_id in ANSWERS),
        runs=2,
        responses=(ResponseSpec(answer, finding_of),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="share that say yes",
                plan_observations=one_observation_per_case_per_run([answer]),
                scorer=said_yes,
                completeness_floor=0.2,
                bar=Bar(
                    0.5, Compared.LOWER_BOUND, Direction.AT_OR_ABOVE, "meets", "misses"
                ),
            ),
        ),
    )
    # The read stops before the last case of the second run.
    last = 2 * len(ANSWERS) - 1
    return run_read(evaluation, answer_of, SETTINGS, lambda: next(asked) >= last)


def test_a_saved_read_reads_back_as_the_report_that_was_saved() -> None:
    report = read_with_every_state()
    metric = report.metric_reports[0]
    # The read has what the layout must carry: a lower bound, reasons, each failure
    # state with a kind, a Skipped response and a case that was never sent.
    assert metric.lower_bound is not None and metric.score_reasons
    assert all(metric.response_failures.values())
    assert metric.response_failure_kinds
    assert report.case_status_counts[CaseStatus.NOT_STARTED] == 1

    assert read_report_from_json(read_report_to_json(report)) == report


def test_the_text_names_its_format_and_gives_each_state_by_its_name() -> None:
    saved = json.loads(read_report_to_json(read_with_every_state()))

    assert saved["format"] == FORMAT
    assert saved["responses"][0] == {
        "run": 1,
        "case_id": "right",
        "name": "answer",
        "state": "Succeeded",
        "value": {"words": ["yes"], "sure": True, "weight": 0.5},
        "kind": None,
    }
    assert saved["case_statuses"][-1] == {
        "run": 2,
        "case_id": "never sent",
        "status": "Not started",
    }
    assert saved["metric_reports"][0]["outcome"] == "Evaluable"
    assert set(saved["metric_reports"][0]["response_failures"]) == {
        "Errored",
        "Malformed",
        "Not returned",
        "Not reached",
    }


def report_with_the_value(value: object) -> ReadReport:
    address = ResponseAddress(1, "a case", "answer")
    return ReadReport(
        eval_name="made-up",
        responses={address: Response(address, ResponseState.SUCCEEDED, value)},
        case_statuses={(1, "a case"): CaseStatus.COMPLETED},
        case_status_counts=MappingProxyType({}),
        metric_reports=(),
    )


@pytest.mark.parametrize(
    "value",
    [("a", "tuple"), {"a set"}, {1: "a number key"}, float("nan"), {"deep": [object()]}],
)
def test_a_value_that_is_not_a_json_value_is_refused_by_its_response(
    value: object,
) -> None:
    with pytest.raises(ValueError, match="'answer' of the case 'a case' in run 1"):
        read_report_to_json(report_with_the_value(value))


def test_the_counts_of_the_case_statuses_are_counted_again_on_reading() -> None:
    # The report is given no counts, and the text holds none.
    text = read_report_to_json(report_with_the_value("yes"))

    assert read_report_from_json(text).case_status_counts == {
        CaseStatus.COMPLETED: 1,
        CaseStatus.STARTED_NOT_COMPLETED: 0,
        CaseStatus.NOT_STARTED: 0,
    }


@pytest.mark.parametrize("text", ['{"format": 2}', '{"eval_name": "x"}', "[]", '"1"'])
def test_text_of_another_format_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="format 1"):
        read_report_from_json(text)
