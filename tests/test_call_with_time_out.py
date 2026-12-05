"""Rules 6 and 7: one call to the system, which returns, raises or passes its time-out."""

from threading import Event

from eval_harness.call_with_time_out import (
    Raised,
    Returned,
    TimedOut,
    call_with_time_out,
)
from eval_harness.eval_definition import Seed

SEED = Seed("seed-1", payload=3)

# Long enough for a call that returns at once, on a busy machine. Only a call that is
# meant to pass its time-out is given the short one, so no test waits longer than that.
LONG_TIME_OUT_SECONDS = 5.0
SHORT_TIME_OUT_SECONDS = 0.05


def test_a_call_that_returns_gives_what_the_system_returned_for_that_seed() -> None:
    def system(seed: Seed) -> object:
        assert isinstance(seed.payload, int)
        return {"seed": seed.id, "doubled": seed.payload * 2}

    result = call_with_time_out(system, SEED, LONG_TIME_OUT_SECONDS)

    assert result == Returned({"seed": "seed-1", "doubled": 6})


def test_a_call_that_returns_nothing_has_still_returned() -> None:
    assert call_with_time_out(lambda seed: None, SEED, LONG_TIME_OUT_SECONDS) == Returned(
        None
    )


def test_a_call_that_raises_gives_the_error_and_its_message() -> None:
    def system(seed: Seed) -> object:
        raise ValueError("a negative number")

    result = call_with_time_out(system, SEED, LONG_TIME_OUT_SECONDS)

    assert result == Raised("ValueError: a negative number")


def test_a_time_out_error_the_system_raises_itself_is_a_raised_error() -> None:
    def system(seed: Seed) -> object:
        raise TimeoutError("the system's own time-out")

    result = call_with_time_out(system, SEED, LONG_TIME_OUT_SECONDS)

    assert isinstance(result, Raised)


def test_a_call_running_at_its_time_out_is_timed_out_whatever_it_answers_later() -> None:
    release = Event()
    answered = Event()

    def system(seed: Seed) -> object:
        release.wait(LONG_TIME_OUT_SECONDS)
        answered.set()
        return "late"

    result = call_with_time_out(system, SEED, SHORT_TIME_OUT_SECONDS)
    assert not answered.is_set()

    release.set()
    assert answered.wait(LONG_TIME_OUT_SECONDS)
    assert result == TimedOut()
