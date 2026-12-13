"""Assembly: gather each planned observation's responses and set its state from theirs."""

from collections.abc import Iterable, Mapping, Sequence
from types import MappingProxyType

from eval_harness.eval_definition import PlannedObservation
from eval_harness.measurement_states import (
    FAILURE_STATES,
    PRESENT_STATES,
    Observation,
    ObservationState,
    Response,
    ResponseAddress,
    ResponseState,
)


def observation_state(states: Iterable[ResponseState]) -> ObservationState:
    """Give the state of an observation from the states of the responses it gathers."""
    gathered = set(states)
    if not gathered:
        raise ValueError("an observation gathers at least one response")
    if not gathered & FAILURE_STATES:
        return ObservationState.COMPLETE
    if gathered & PRESENT_STATES:
        return ObservationState.DEGRADED
    # A failure that is not present is Not returned or Not reached.
    return ObservationState.ABSENT


def assemble_observations(
    planned: Sequence[PlannedObservation],
    responses: Mapping[ResponseAddress, Response],
    expected: Mapping[str, object],
) -> tuple[Observation, ...]:
    """Build each planned observation from the read's responses, which stay unchanged.

    `expected` holds what each case of the eval expects, by case id.
    """
    return tuple(_assemble_one(plan, responses, expected) for plan in planned)


def _assemble_one(
    plan: PlannedObservation,
    responses: Mapping[ResponseAddress, Response],
    expected: Mapping[str, object],
) -> Observation:
    # Every address is in `responses`: `plan_read` checks each one against the eval, and
    # a read gives one response for every run, case and response name.
    gathered = {address: responses[address] for address in plan.gathers}
    states = {response.state for response in gathered.values()}
    state = observation_state(states)
    degraded = state is ObservationState.DEGRADED
    return Observation(
        id=plan.id,
        state=state,
        # Read-only, so that the state stays true of the responses it was set from.
        responses=MappingProxyType(gathered),
        failure_states=frozenset(states & FAILURE_STATES) if degraded else frozenset(),
        expected=MappingProxyType(
            {address.case_id: expected[address.case_id] for address in plan.gathers}
        ),
    )
