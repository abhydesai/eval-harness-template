"""Rule 34: a read report saved as JSON text reads back as the report that was saved."""

import json
from collections.abc import Sequence
from enum import StrEnum
from itertools import count
from types import MappingProxyType

import pytest

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    DidNotComeBack,
    Direction,
    Estimate,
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
    Outcome,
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

    assert saved["format"] == FORMAT == 1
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


class Answer(StrEnum):
    YES = "yes"


LIST_THAT_HOLDS_ITSELF: list[object] = []
LIST_THAT_HOLDS_ITSELF.append(LIST_THAT_HOLDS_ITSELF)
DICT_THAT_HOLDS_ITSELF: dict[str, object] = {}
DICT_THAT_HOLDS_ITSELF["self"] = {"deeper": DICT_THAT_HOLDS_ITSELF}


@pytest.mark.parametrize(
    "value",
    [
        ("a", "tuple"),
        {"a set"},
        {1: "a number key"},
        float("nan"),
        {"deep": [object()]},
        # It equals the text "yes", and would read back as that text.
        {"answer": Answer.YES},
        LIST_THAT_HOLDS_ITSELF,
        DICT_THAT_HOLDS_ITSELF,
    ],
)
def test_a_value_that_is_not_a_json_value_is_refused_by_its_response(
    value: object,
) -> None:
    with pytest.raises(ValueError, match="'answer' of the case 'a case' in run 1"):
        read_report_to_json(report_with_the_value(value))


def test_a_value_that_holds_one_list_in_two_places_is_saved() -> None:
    shared = ["yes"]
    report = report_with_the_value({"first": shared, "second": shared})

    saved = read_report_from_json(read_report_to_json(report))

    assert list(saved.responses.values()) == list(report.responses.values())


def test_the_counts_of_the_case_statuses_are_counted_again_on_reading() -> None:
    # The report is given no counts, and the text holds none.
    text = read_report_to_json(report_with_the_value("yes"))

    assert read_report_from_json(text).case_status_counts == {
        CaseStatus.COMPLETED: 1,
        CaseStatus.STARTED_NOT_COMPLETED: 0,
        CaseStatus.NOT_STARTED: 0,
    }


@pytest.mark.parametrize(
    "text", ['{"format": 2}', '{"format": true}', '{"eval_name": "x"}', "[]", '"1"']
)
def test_text_of_another_format_is_refused(text: str) -> None:
    with pytest.raises(ValueError, match="format 1"):
        read_report_from_json(text)


def read_with_a_calculation(number: float) -> ReadReport:
    """A read of one case whose metric has a calculation that gives the number."""

    def calculate(complete_observations: Sequence[Observation]) -> Estimate:
        return Estimate(number, lower_bound=number / 2)

    evaluation = Eval(
        name="a calculation",
        cases=(Case("right", input=None),),
        runs=1,
        responses=(ResponseSpec("answer", finding_of),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="a number that is not a mean",
                plan_observations=one_observation_per_case_per_run(["answer"]),
                calculate=calculate,
                completeness_floor=0.0,
            ),
        ),
    )
    return run_read(evaluation, answer_of, SETTINGS)


def test_a_read_of_a_metric_with_a_calculation_reads_back_as_it_was_saved() -> None:
    report = read_with_a_calculation(0.75)
    metric = report.metric_reports[0]
    assert (metric.number, metric.lower_bound, metric.scores) == (0.75, 0.375, {})

    assert read_report_from_json(read_report_to_json(report)) == report


def test_a_report_with_a_number_that_is_not_finite_is_refused() -> None:
    with pytest.raises(ValueError, match="JSON"):
        read_report_to_json(read_with_a_calculation(float("inf")))


# Written by hand, and not by `read_report_to_json`: a change to the layout that keeps
# the format number would leave text like this unreadable, and fails this test.
TEXT_OF_FORMAT_1 = """
{
  "format": 1,
  "eval_name": "by hand",
  "responses": [
    {"run": 1, "case_id": "a", "name": "answer", "state": "Errored",
     "value": null, "kind": "refused"}
  ],
  "case_statuses": [{"run": 1, "case_id": "a", "status": "Completed"}],
  "metric_reports": [
    {"metric_name": "made-up", "outcome": "Ineligible", "number": null,
     "lower_bound": null, "against_target": null, "has_bar": false,
     "bar_met": null, "scores": {},
     "score_reasons": {}, "cases_of_scores": {}, "completeness": 0.0,
     "completeness_floor": 0.5,
     "planned_count": 1, "complete_count": 0,
     "complete_with_none_succeeded_count": 0,
     "degraded": {"count": 1, "share": 1.0},
     "absent": {"count": 0, "share": 0.0},
     "response_failures": {"Errored": 1, "Malformed": 0, "Not returned": 0,
                           "Not reached": 0},
     "response_failure_kinds": [{"state": "Errored", "kind": "refused", "count": 1}]}
  ]
}
"""


def test_text_of_format_1_written_by_hand_is_read() -> None:
    report = read_report_from_json(TEXT_OF_FORMAT_1)

    address = ResponseAddress(1, "a", "answer")
    assert report.responses[address].kind == "refused"
    assert report.case_statuses == {(1, "a"): CaseStatus.COMPLETED}
    metric = report.metric_reports[0]
    assert (metric.outcome, metric.degraded.share) == (Outcome.INELIGIBLE, 1.0)
    assert metric.response_failure_kinds == {(ResponseState.ERRORED, "refused"): 1}


def test_text_of_format_1_that_lacks_a_field_is_refused_by_the_field() -> None:
    text = TEXT_OF_FORMAT_1.replace('"cases_of_scores": {}, ', "")

    with pytest.raises(ValueError, match="lacks the field 'cases_of_scores'"):
        read_report_from_json(text)


def test_text_that_lacks_the_share_of_a_count_is_refused_by_the_field() -> None:
    whole = '"degraded": {"count": 1, "share": 1.0}'
    assert whole in TEXT_OF_FORMAT_1
    text = TEXT_OF_FORMAT_1.replace(whole, '"degraded": {"count": 1}')

    with pytest.raises(ValueError, match="lacks the field 'share'"):
        read_report_from_json(text)
