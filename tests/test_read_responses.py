"""Rules 4 to 6, 8 and 12: from what one call gave back to the state of each response."""

from dataclasses import astuple
from typing import Any

import pytest

from eval_harness.call_with_time_out import (
    CallResult,
    NotSent,
    Raised,
    Returned,
    TimedOut,
)
from eval_harness.eval_definition import (
    DidNotComeBack,
    Finding,
    Here,
    LeftOutByTheSystem,
    NotHere,
    Reader,
    ReportedError,
    ResponseSpec,
    Seed,
    WrongShape,
)
from eval_harness.measurement_states import Response, ResponseState, SeedStatus
from eval_harness.read_responses import read_responses, seed_status

SUCCEEDED = ResponseState.SUCCEEDED
SKIPPED = ResponseState.SKIPPED
ERRORED = ResponseState.ERRORED
MALFORMED = ResponseState.MALFORMED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

COMPLETED = SeedStatus.COMPLETED
STARTED_NOT_COMPLETED = SeedStatus.STARTED_NOT_COMPLETED
NOT_STARTED = SeedStatus.NOT_STARTED

SEED = Seed("seed-1", payload=None)


def reports(finding: Finding) -> Reader:
    """A reader that reports the same finding whatever came back."""
    return lambda returned: finding


def read_one(
    finding: Finding, status: SeedStatus = COMPLETED, returned: object = "anything"
) -> Response:
    specs = [ResponseSpec("a", reports(finding))]
    (response,) = read_responses(specs, 1, SEED, Returned(returned), status)
    return response


@pytest.mark.parametrize(
    ("finding", "state"),
    [
        (Here(7), SUCCEEDED),
        (WrongShape(), MALFORMED),
        (ReportedError(), ERRORED),
        (LeftOutByTheSystem(), SKIPPED),
        (DidNotComeBack(), NOT_RETURNED),
    ],
    ids=lambda value: type(value).__name__,
)
def test_a_finding_that_says_what_happened_gives_its_state_whatever_the_seed_status(
    finding: Finding, state: ResponseState
) -> None:
    for status in (COMPLETED, STARTED_NOT_COMPLETED):
        assert read_one(finding, status).state is state


def test_a_response_that_is_not_here_is_skipped_only_when_the_seed_completed() -> None:
    assert read_one(NotHere(), COMPLETED).state is SKIPPED
    assert read_one(NotHere(), STARTED_NOT_COMPLETED).state is NOT_REACHED


def test_a_response_that_is_here_succeeded_with_its_value_and_so_for_an_empty_list() -> (
    None
):
    assert astuple(read_one(Here([1, 2])))[1:] == (SUCCEEDED, [1, 2], None)
    assert astuple(read_one(Here([])))[1:] == (SUCCEEDED, [], None)


def test_a_response_carries_its_run_its_seed_and_its_name() -> None:
    specs = [ResponseSpec("a", reports(Here(1))), ResponseSpec("b", reports(Here(2)))]

    responses = read_responses(specs, 2, SEED, Returned("anything"), COMPLETED)

    assert [astuple(response.address) for response in responses] == [
        (2, "seed-1", "a"),
        (2, "seed-1", "b"),
    ]


def test_each_response_gets_the_state_of_its_own_reader_whatever_the_others_are() -> None:
    findings = {
        "a": ReportedError(),
        "b": Here(1),
        "c": NotHere(),
        "d": WrongShape(),
        "e": LeftOutByTheSystem(),
    }
    specs = [ResponseSpec(name, reports(finding)) for name, finding in findings.items()]

    responses = read_responses(
        specs, 1, SEED, Returned("anything"), STARTED_NOT_COMPLETED
    )

    assert {response.address.name: response.state for response in responses} == {
        "a": ERRORED,
        "b": SUCCEEDED,
        "c": NOT_REACHED,
        "d": MALFORMED,
        "e": SKIPPED,
    }


@pytest.mark.parametrize(
    ("call_result", "state", "kind"),
    [
        (Raised("ValueError: no"), ERRORED, None),
        (TimedOut(), NOT_RETURNED, "time-out"),
        (NotSent(), NOT_REACHED, None),
    ],
    ids=lambda value: type(value).__name__,
)
def test_a_call_that_gave_nothing_back_gives_one_state_to_every_response_unread(
    call_result: CallResult, state: ResponseState, kind: str | None
) -> None:
    def must_not_be_called(returned: object) -> Finding:
        raise AssertionError("there is nothing for a reader to read")

    specs = [ResponseSpec(name, must_not_be_called) for name in ("a", "b")]

    responses = read_responses(specs, 1, SEED, call_result, STARTED_NOT_COMPLETED)

    assert [(r.state, r.value, r.kind) for r in responses] == [(state, None, kind)] * 2


@pytest.mark.parametrize("returned", [None, "", [], {}, 0])
def test_every_reader_is_given_what_the_call_returned_and_so_for_an_empty_value(
    returned: object,
) -> None:
    given: list[object] = []

    def reader(value: object) -> Finding:
        given.append(value)
        return Here(value)

    specs = [ResponseSpec("a", reader), ResponseSpec("b", reader)]
    responses = read_responses(specs, 1, SEED, Returned(returned), COMPLETED)

    assert len(given) == 2
    assert all(value is returned for value in given)
    assert [response.state for response in responses] == [SUCCEEDED, SUCCEEDED]


def test_a_kind_given_by_a_reader_stays_on_the_response() -> None:
    assert read_one(WrongShape("not a list")).kind == "not a list"
    assert read_one(ReportedError("refused")).kind == "refused"
    assert read_one(DidNotComeBack("cut off")).kind == "cut off"


def test_a_reader_that_reports_something_other_than_a_finding_ends_the_read() -> None:
    def reports_a_state(returned: object) -> Any:
        return "Succeeded"

    specs = [ResponseSpec("a", reports_a_state)]
    with pytest.raises(TypeError, match="'a'"):
        read_responses(specs, 1, SEED, Returned("anything"), COMPLETED)


@pytest.mark.parametrize(
    ("call_result", "completed", "status"),
    [
        (NotSent(), True, NOT_STARTED),
        (Returned("anything"), True, COMPLETED),
        (Returned("anything"), False, STARTED_NOT_COMPLETED),
        (Raised("ValueError: no"), True, STARTED_NOT_COMPLETED),
        (TimedOut(), True, STARTED_NOT_COMPLETED),
    ],
)
def test_a_seed_is_completed_only_when_its_call_returned_and_the_eval_says_so(
    call_result: CallResult, completed: bool, status: SeedStatus
) -> None:
    assert seed_status(call_result, lambda returned: completed) is status


def test_the_check_for_completed_is_given_what_the_call_returned() -> None:
    def process_completed(returned: object) -> bool:
        return returned == {"done": True}

    assert seed_status(Returned({"done": True}), process_completed) is COMPLETED
    assert (
        seed_status(Returned({"done": False}), process_completed) is STARTED_NOT_COMPLETED
    )
