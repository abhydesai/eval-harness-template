"""The three sets of states, a response, an observation, and what each state counts as."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class ResponseState(Enum):
    SUCCEEDED = "Succeeded"
    SKIPPED = "Skipped"
    ERRORED = "Errored"
    MALFORMED = "Malformed"
    NOT_RETURNED = "Not returned"
    NOT_REACHED = "Not reached"


class ObservationState(Enum):
    COMPLETE = "Complete"
    DEGRADED = "Degraded"
    ABSENT = "Absent"


class Outcome(Enum):
    INELIGIBLE = "Ineligible"
    NOT_QUALIFIED = "Not qualified"
    EVALUABLE = "Evaluable"


class CaseStatus(Enum):
    NOT_STARTED = "Not started"
    STARTED_NOT_COMPLETED = "Started, not completed"
    COMPLETED = "Completed"


FAILURE_STATES = frozenset(
    {
        ResponseState.ERRORED,
        ResponseState.MALFORMED,
        ResponseState.NOT_RETURNED,
        ResponseState.NOT_REACHED,
    }
)

# A present response came back in some form. Errored is present: the system answered,
# with an error. Not returned is not, because the response may have errored or been lost.
PRESENT_STATES = frozenset(
    {ResponseState.SUCCEEDED, ResponseState.ERRORED, ResponseState.MALFORMED}
)


@dataclass(frozen=True)
class ResponseAddress:
    """Which response: the run, numbered from 1, the case and the response's name."""

    run: int
    case_id: str
    name: str


@dataclass(frozen=True)
class Response:
    """One named output of the system for one case in one run, in one state."""

    address: ResponseAddress
    state: ResponseState
    value: object = None  # set only when Succeeded
    kind: str | None = None  # a finer kind under the state


@dataclass(frozen=True)
class Observation:
    """The responses a metric gathers into one unit of its number, with a state."""

    id: str
    state: ObservationState
    responses: Mapping[ResponseAddress, Response]
    failure_states: frozenset[ResponseState]  # not empty only when Degraded
    # What each case expects, by case id, for the cases whose responses it gathers
    expected: Mapping[str, object]
