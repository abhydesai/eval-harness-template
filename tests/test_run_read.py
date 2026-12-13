"""Rules 26 and 29: one whole read, an eval's own errors, and the case status counts."""

from collections.abc import MutableMapping, Sequence
from dataclasses import replace
from typing import Any

import pytest

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    Criterion,
    DidNotComeBack,
    Direction,
    Estimate,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    Reader,
    ReportedError,
    ResponseSpec,
    at_least_complete_observations,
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
from eval_harness.report_metric import CountAndShare, MetricReport
from eval_harness.run_read import ReadReport, run_read
from eval_harness.swap_points import ReadSettings

SUCCEEDED = ResponseState.SUCCEEDED
ERRORED = ResponseState.ERRORED
MALFORMED = ResponseState.MALFORMED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

COMPLETED = CaseStatus.COMPLETED
STARTED_NOT_COMPLETED = CaseStatus.STARTED_NOT_COMPLETED
NOT_STARTED = CaseStatus.NOT_STARTED

# Long enough for a call that returns at once, on a busy machine.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)

# What the made-up system returns for each case: its findings by response name. The
# first gives a Complete observation of both responses, the second a Degraded one, and
# the third an Absent one, because neither of its responses is present.
ANSWERS: dict[str, dict[str, Finding]] = {
    "all-there": {"a": Here(1), "b": Here(2)},
    "b-refused": {"a": Here(1), "b": ReportedError("refused")},
    "a-lost": {"a": DidNotComeBack("lost")},
}


def answer_from_the_table(case: Case) -> object:
    return ANSWERS[case.id]


def found_under(name: str) -> Reader:
    """A reader for a system that returns its findings by response name."""

    def read(returned: object) -> Finding:
        assert isinstance(returned, dict)
        return returned.get(name, NotHere())

    return read


def answered_b(returned: object) -> bool:
    """The made-up process has completed when it gave an answer for "b"."""
    assert isinstance(returned, dict)
    return "b" in returned


def share_whose_a_is_one(complete_observations: Sequence[Observation]) -> Estimate:
    values = [
        response.value
        for observation in complete_observations
        for address, response in observation.responses.items()
        if address.name == "a"
    ]
    return Estimate(values.count(1) / len(values))


BAR = Bar(
    target=1.0,
    compared=Compared.NUMBER,
    direction=Direction.AT_OR_ABOVE,
    words_when_met="meets the target",
    words_when_not_met="misses the target",
    criteria=(at_least_complete_observations(1),),
)
BOTH = Metric(
    name="both responses",
    plan_observations=one_observation_per_case_per_run(["a", "b"]),
    calculate=share_whose_a_is_one,
    completeness_floor=0.3,
    bar=BAR,
)
# The same responses give this metric other observations: it gathers only "a", so the
# case whose "b" was refused is Complete for it.
ONLY_A = Metric(
    name="only a",
    plan_observations=one_observation_per_case_per_run(["a"]),
    calculate=share_whose_a_is_one,
    completeness_floor=0.9,
)
EVAL = Eval(
    name="made-up",
    cases=tuple(Case(case_id, input=None) for case_id in ANSWERS),
    runs=1,
    responses=(ResponseSpec("a", found_under("a")), ResponseSpec("b", found_under("b"))),
    process_completed=answered_b,
    metrics=(BOTH, ONLY_A),
)


def test_a_read_with_a_complete_a_degraded_and_an_absent_observation_reports_all() -> (
    None
):
    report = run_read(EVAL, answer_from_the_table, SETTINGS)

    responses = [
        Response(ResponseAddress(1, "all-there", "a"), SUCCEEDED, value=1),
        Response(ResponseAddress(1, "all-there", "b"), SUCCEEDED, value=2),
        Response(ResponseAddress(1, "b-refused", "a"), SUCCEEDED, value=1),
        Response(ResponseAddress(1, "b-refused", "b"), ERRORED, kind="refused"),
        Response(ResponseAddress(1, "a-lost", "a"), NOT_RETURNED, kind="lost"),
        Response(ResponseAddress(1, "a-lost", "b"), NOT_REACHED),
    ]
    assert report == ReadReport(
        eval_name="made-up",
        responses={response.address: response for response in responses},
        case_statuses={
            (1, "all-there"): COMPLETED,
            (1, "b-refused"): COMPLETED,
            (1, "a-lost"): STARTED_NOT_COMPLETED,
        },
        case_status_counts={NOT_STARTED: 0, STARTED_NOT_COMPLETED: 1, COMPLETED: 2},
        metric_reports=(
            MetricReport(
                metric_name="both responses",
                outcome=Outcome.EVALUABLE,
                number=1.0,
                lower_bound=None,
                against_target="meets the target",
                has_bar=True,
                bar_met=True,
                scores={},
                score_reasons={},
                cases_of_scores={},
                completeness=1 / 3,
                completeness_floor=0.3,
                planned_count=3,
                complete_count=1,
                complete_with_none_succeeded_count=0,
                degraded=CountAndShare(count=1, share=1 / 3),
                absent=CountAndShare(count=1, share=1 / 3),
                response_failures={
                    ERRORED: 1,
                    MALFORMED: 0,
                    NOT_RETURNED: 1,
                    NOT_REACHED: 1,
                },
                response_failure_kinds={
                    (ERRORED, "refused"): 1,
                    (NOT_RETURNED, "lost"): 1,
                },
            ),
            MetricReport(
                metric_name="only a",
                outcome=Outcome.INELIGIBLE,
                number=None,
                lower_bound=None,
                against_target=None,
                has_bar=False,
                bar_met=None,
                scores={},
                score_reasons={},
                cases_of_scores={},
                completeness=2 / 3,
                completeness_floor=0.9,
                planned_count=3,
                complete_count=2,
                complete_with_none_succeeded_count=0,
                degraded=CountAndShare(count=0, share=0.0),
                absent=CountAndShare(count=1, share=1 / 3),
                response_failures={
                    ERRORED: 0,
                    MALFORMED: 0,
                    NOT_RETURNED: 1,
                    NOT_REACHED: 0,
                },
                response_failure_kinds={(NOT_RETURNED, "lost"): 1},
            ),
        ),
    )


class BrokenEvalCodeError(Exception):
    """Raised by the part of the eval that a test has broken on purpose."""


def broken(*_: object) -> Any:
    """Stands in for any function an eval's author supplies, and raises."""
    raise BrokenEvalCodeError


BROKEN_BAR = replace(BAR, criteria=(Criterion("broken", broken),))


@pytest.mark.parametrize(
    "evaluation",
    [
        pytest.param(
            replace(EVAL, responses=(ResponseSpec("a", broken), EVAL.responses[1])),
            id="a reader",
        ),
        pytest.param(replace(EVAL, process_completed=broken), id="process_completed"),
        pytest.param(
            replace(EVAL, metrics=(replace(BOTH, plan_observations=broken),)),
            id="plan_observations",
        ),
        pytest.param(
            replace(EVAL, metrics=(replace(BOTH, calculate=broken),)), id="calculate"
        ),
        pytest.param(
            replace(EVAL, metrics=(replace(BOTH, calculate=None, scorer=broken),)),
            id="a scorer",
        ),
        pytest.param(
            replace(EVAL, metrics=(replace(BOTH, bar=BROKEN_BAR),)), id="a criterion"
        ),
    ],
)
def test_an_error_raised_by_the_evals_own_code_ends_the_read_with_that_error(
    evaluation: Eval,
) -> None:
    with pytest.raises(BrokenEvalCodeError):
        run_read(evaluation, answer_from_the_table, SETTINGS)


def test_a_scorer_is_given_what_each_case_expects_and_the_system_is_not() -> None:
    expected_seen_by_the_system: list[object] = []

    def doubles(case: Case) -> object:
        expected_seen_by_the_system.append(case.expected)
        assert isinstance(case.input, int)
        return case.input * 2

    def is_the_expected_number(complete_observation: Observation) -> float:
        (response,) = complete_observation.responses.values()
        (expected,) = complete_observation.expected.values()
        return response.value == expected

    evaluation = Eval(
        name="doubling",
        cases=(Case("two", 2, expected=4), Case("three", 3, expected=7)),
        runs=1,
        responses=(ResponseSpec("doubled", Here),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="doubled as expected",
                plan_observations=one_observation_per_case_per_run(["doubled"]),
                scorer=is_the_expected_number,
                completeness_floor=1.0,
            ),
        ),
    )

    report = run_read(evaluation, doubles, SETTINGS)

    assert report.metric_reports[0].scores == {"two, run 1": 1.0, "three, run 1": 0.0}
    assert expected_seen_by_the_system == [None, None]


def test_the_case_status_counts_cover_every_case_in_every_run() -> None:
    cases_sent: list[str] = []

    def system(case: Case) -> object:
        cases_sent.append(case.id)
        return ANSWERS[case.id]

    evaluation = replace(EVAL, runs=2)
    # Stopped after the first case of the second run: two cases are never sent.
    report = run_read(evaluation, system, SETTINGS, lambda: len(cases_sent) == 4)

    assert report.case_status_counts == {
        NOT_STARTED: 2,
        STARTED_NOT_COMPLETED: 1,
        COMPLETED: 3,
    }
    assert sum(report.case_status_counts.values()) == len(EVAL.cases) * 2
    assert not isinstance(report.case_status_counts, MutableMapping)
