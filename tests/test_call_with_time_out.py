"""Rules 6 and 7: one call to the system, which returns, raises or passes its time-out."""

from dataclasses import dataclass
from threading import Event

from eval_harness.call_with_time_out import (
    Raised,
    Returned,
    TimedOut,
    call_with_time_out,
)
from eval_harness.eval_definition import Case

CASE = Case("case-1", input=3)

# Long enough for a call that returns at once, on a busy machine. Only a call that is
# meant to pass its time-out is given the short one, so no test waits longer than that.
LONG_TIME_OUT_SECONDS = 5.0
SHORT_TIME_OUT_SECONDS = 0.05


def test_a_call_that_returns_gives_what_the_system_returned_for_that_case() -> None:
    def system(case: Case) -> object:
        assert isinstance(case.input, int)
        return {"case": case.id, "doubled": case.input * 2}

    result = call_with_time_out(system, CASE, LONG_TIME_OUT_SECONDS)

    assert result == Returned({"case": "case-1", "doubled": 6})


def test_the_system_is_given_the_case_without_what_is_expected_of_it() -> None:
    given: list[Case] = []
    case = Case("case-1", input=3, expected=6)

    call_with_time_out(given.append, case, LONG_TIME_OUT_SECONDS)

    assert given == [Case("case-1", input=3, expected=None)]


@dataclass(frozen=True)
class CaseThatPutsExpectedBack(Case):
    """A case that sets `expected` again each time it is built, from another field."""

    kept: object = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "expected", self.kept)


def test_the_system_is_given_a_plain_case_whatever_subclass_the_case_is() -> None:
    given: list[Case] = []
    case = CaseThatPutsExpectedBack("case-1", input=3, kept=6)
    assert case.expected == 6

    call_with_time_out(given.append, case, LONG_TIME_OUT_SECONDS)

    assert given == [Case("case-1", input=3, expected=None)]


def test_a_call_that_returns_nothing_has_still_returned() -> None:
    assert call_with_time_out(lambda case: None, CASE, LONG_TIME_OUT_SECONDS) == Returned(
        None
    )


def test_a_call_that_raises_gives_the_error_and_its_message() -> None:
    def system(case: Case) -> object:
        raise ValueError("a negative number")

    result = call_with_time_out(system, CASE, LONG_TIME_OUT_SECONDS)

    assert result == Raised("ValueError: a negative number")


def test_a_time_out_error_the_system_raises_itself_is_a_raised_error() -> None:
    def system(case: Case) -> object:
        raise TimeoutError("the system's own time-out")

    result = call_with_time_out(system, CASE, LONG_TIME_OUT_SECONDS)

    assert isinstance(result, Raised)


def test_a_call_running_at_its_time_out_is_timed_out_whatever_it_answers_later() -> None:
    release = Event()
    answered = Event()

    def system(case: Case) -> object:
        release.wait(LONG_TIME_OUT_SECONDS)
        answered.set()
        return "late"

    result = call_with_time_out(system, CASE, SHORT_TIME_OUT_SECONDS)
    assert not answered.is_set()

    release.set()
    assert answered.wait(LONG_TIME_OUT_SECONDS)
    assert result == TimedOut()
