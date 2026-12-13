"""Rules 13 to 15: an observation's state, its failure states, and unchanged responses."""

from collections.abc import MutableMapping
from itertools import permutations, product

import pytest

from eval_harness.assemble_observations import assemble_observations, observation_state
from eval_harness.eval_definition import PlannedObservation
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    Response,
    ResponseAddress,
    ResponseState,
)

SUCCEEDED = ResponseState.SUCCEEDED
SKIPPED = ResponseState.SKIPPED
ERRORED = ResponseState.ERRORED
MALFORMED = ResponseState.MALFORMED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

COMPLETE = ObservationState.COMPLETE
DEGRADED = ObservationState.DEGRADED
ABSENT = ObservationState.ABSENT


def states_the_rules_allow(states: tuple[ResponseState, ...]) -> list[ObservationState]:
    """Every observation state whose row in the measurement rules fits these states."""
    present = {SUCCEEDED, ERRORED, MALFORMED}
    failures = {ERRORED, MALFORMED, NOT_RETURNED, NOT_REACHED}
    fitting = []
    if all(state in {SUCCEEDED, SKIPPED} for state in states):
        fitting.append(COMPLETE)
    if any(s in present for s in states) and any(s in failures for s in states):
        fitting.append(DEGRADED)
    if not any(s in present for s in states) and any(
        s in {NOT_RETURNED, NOT_REACHED} for s in states
    ):
        fitting.append(ABSENT)
    return fitting


@pytest.mark.parametrize(
    ("states", "expected"),
    [
        ((SUCCEEDED, SKIPPED), COMPLETE),
        ((SKIPPED, SKIPPED), COMPLETE),
        ((SUCCEEDED, NOT_REACHED), DEGRADED),
        ((ERRORED,), DEGRADED),
        ((MALFORMED, NOT_RETURNED), DEGRADED),
        ((NOT_REACHED, NOT_REACHED), ABSENT),
        ((NOT_RETURNED,), ABSENT),
        ((SKIPPED, SKIPPED, SKIPPED, SKIPPED, NOT_REACHED), ABSENT),
    ],
)
def test_the_rows_of_the_measurement_rules_give_their_observation_state(
    states: tuple[ResponseState, ...], expected: ObservationState
) -> None:
    assert observation_state(states) is expected


def test_every_combination_up_to_three_responses_has_exactly_one_state() -> None:
    for count in (1, 2, 3):
        for states in product(ResponseState, repeat=count):
            assert states_the_rules_allow(states) == [observation_state(states)]


def test_the_order_of_the_responses_does_not_change_the_state() -> None:
    for states in product(ResponseState, repeat=3):
        orders = {observation_state(order) for order in permutations(states)}
        assert len(orders) == 1


def test_an_observation_that_gathers_no_response_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one response"):
        observation_state([])


def response(name: str, state: ResponseState) -> Response:
    return Response(ResponseAddress(1, "case-1", name), state)


def assemble_one(*responses: Response) -> Observation:
    by_address = {r.address: r for r in responses}
    planned = [PlannedObservation("only", frozenset(by_address))]
    (observation,) = assemble_observations(planned, by_address, {"case-1": None})
    return observation


def test_a_degraded_observation_is_marked_with_its_failure_states() -> None:
    observation = assemble_one(
        response("a", SUCCEEDED), response("b", ERRORED), response("c", NOT_REACHED)
    )
    assert observation.state is DEGRADED
    assert observation.failure_states == {ERRORED, NOT_REACHED}


def test_complete_and_absent_observations_carry_no_failure_states() -> None:
    complete = assemble_one(response("a", SUCCEEDED), response("b", SKIPPED))
    absent = assemble_one(response("a", NOT_RETURNED), response("b", NOT_REACHED))
    assert (complete.state, complete.failure_states) == (COMPLETE, frozenset())
    assert (absent.state, absent.failure_states) == (ABSENT, frozenset())


def test_assembly_gathers_only_the_planned_responses_and_leaves_them_unchanged() -> None:
    gathered = Response(ResponseAddress(1, "case-1", "a"), SUCCEEDED, value=[1, 2])
    other = Response(ResponseAddress(2, "case-1", "a"), ERRORED, kind="refused")
    responses = {gathered.address: gathered, other.address: other}
    planned = [PlannedObservation("first run", frozenset({gathered.address}))]

    (observation,) = assemble_observations(planned, responses, {"case-1": None})

    assert dict(observation.responses) == {gathered.address: gathered}
    assert observation.responses[gathered.address] is gathered
    assert responses == {gathered.address: gathered, other.address: other}


def test_an_observation_holds_what_is_expected_of_the_cases_it_gathers_and_no_other() -> (
    None
):
    first = Response(ResponseAddress(1, "case-1", "a"), SUCCEEDED)
    second = Response(ResponseAddress(1, "case-2", "a"), SUCCEEDED)
    responses = {first.address: first, second.address: second}
    planned = [
        PlannedObservation("first case", frozenset({first.address})),
        PlannedObservation("both cases", frozenset(responses)),
    ]
    expected = {"case-1": "one", "case-2": None, "case-3": "never gathered"}

    of_one, of_both = assemble_observations(planned, responses, expected)

    assert of_one.expected == {"case-1": "one"}
    assert of_both.expected == {"case-1": "one", "case-2": None}


def test_the_responses_of_an_assembled_observation_cannot_be_replaced() -> None:
    observation = assemble_one(response("a", SUCCEEDED))
    assert not isinstance(observation.responses, MutableMapping)
    assert not isinstance(observation.expected, MutableMapping)
