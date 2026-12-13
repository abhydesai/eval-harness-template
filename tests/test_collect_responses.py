"""Rules 3 and 9 to 11: the loop over runs and cases, the stop and the retries."""

from collections.abc import Callable, MutableMapping
from threading import Event

from eval_harness.collect_responses import Collected, collect_responses
from eval_harness.eval_definition import (
    Case,
    Estimate,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    Reader,
    ReportedError,
    ResponseSpec,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import CaseStatus, ResponseAddress, ResponseState
from eval_harness.plan_read import ReadPlan, plan_read
from eval_harness.swap_points import ReadSettings, StopCheck, never_stop

SUCCEEDED = ResponseState.SUCCEEDED
SKIPPED = ResponseState.SKIPPED
ERRORED = ResponseState.ERRORED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

COMPLETED = CaseStatus.COMPLETED
STARTED_NOT_COMPLETED = CaseStatus.STARTED_NOT_COMPLETED
NOT_STARTED = CaseStatus.NOT_STARTED

CASE_IDS = ("case-1", "case-2", "case-3")
NAMES = ("a", "b")

# Long enough for a call that returns at once, on a busy machine. Only the test whose
# call is meant to pass its time-out sets a short one.
LONG_TIME_OUT_SECONDS = 5.0

BOTH_HERE: dict[str, Finding] = {"a": Here(1), "b": Here(2)}
A_ERRORED: dict[str, Finding] = {"a": ReportedError(), "b": Here(2)}
B_ERRORED: dict[str, Finding] = {"a": Here(1), "b": ReportedError()}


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


def plan_with(
    retries: int = 0, runs: int = 2, time_out_seconds: float = LONG_TIME_OUT_SECONDS
) -> ReadPlan:
    evaluation = Eval(
        name="made-up",
        cases=tuple(Case(case_id, input=None) for case_id in CASE_IDS),
        runs=runs,
        responses=tuple(ResponseSpec(name, found_under(name)) for name in NAMES),
        process_completed=answered_b,
        metrics=(
            Metric(
                name="any",
                plan_observations=one_observation_per_case_per_run(NAMES),
                calculate=lambda complete_observations: Estimate(1.0),
                completeness_floor=0.0,
            ),
        ),
    )
    return plan_read(evaluation, ReadSettings(time_out_seconds, retries))


class RecordingSystem:
    """A system that gives each call the next of its answers, and then its last one."""

    def __init__(self, *answers: dict[str, Finding]) -> None:
        self.answers = list(answers)
        self.cases_sent: list[str] = []

    def __call__(self, case: Case) -> object:
        self.cases_sent.append(case.id)
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


def stop_once(condition: Callable[[], bool]) -> StopCheck:
    """A stop check that is true from the first time the condition holds."""
    stopped = False

    def should_stop() -> bool:
        nonlocal stopped
        stopped = stopped or condition()
        return stopped

    return should_stop


def states(collected: Collected, run: int, case_id: str) -> list[ResponseState]:
    return [
        collected.responses[ResponseAddress(run, case_id, name)].state for name in NAMES
    ]


def test_a_read_gives_a_response_per_run_case_and_name_and_a_status_per_case() -> None:
    system = RecordingSystem(BOTH_HERE)

    collected = collect_responses(plan_with(), system, never_stop)

    assert set(collected.responses) == {
        ResponseAddress(run, case_id, name)
        for run in (1, 2)
        for case_id in CASE_IDS
        for name in NAMES
    }
    assert all(
        response.address == address for address, response in collected.responses.items()
    )
    assert collected.case_statuses == {
        (run, case_id): COMPLETED for run in (1, 2) for case_id in CASE_IDS
    }
    assert system.cases_sent == list(CASE_IDS) * 2


def test_a_response_that_is_not_there_follows_the_status_of_its_own_case() -> None:
    system = RecordingSystem({"a": Here(1)}, {"b": Here(2)})

    collected = collect_responses(plan_with(runs=1), system, never_stop)

    assert states(collected, 1, "case-1") == [SUCCEEDED, NOT_REACHED]
    assert collected.case_statuses[1, "case-1"] is STARTED_NOT_COMPLETED
    assert states(collected, 1, "case-2") == [SKIPPED, SUCCEEDED]
    assert collected.case_statuses[1, "case-2"] is COMPLETED


def test_after_a_stop_the_system_is_not_called_and_every_case_left_is_not_reached() -> (
    None
):
    system = RecordingSystem(BOTH_HERE)
    should_stop = stop_once(lambda: len(system.cases_sent) == 2)

    collected = collect_responses(plan_with(), system, should_stop)

    assert system.cases_sent == ["case-1", "case-2"]
    never_sent = [(1, "case-3")] + [(2, case_id) for case_id in CASE_IDS]
    for run, case_id in never_sent:
        assert states(collected, run, case_id) == [NOT_REACHED, NOT_REACHED]
        assert collected.case_statuses[run, case_id] is NOT_STARTED
    assert len(collected.responses) == 12
    assert len(collected.case_statuses) == 6


def test_a_case_sent_before_the_stop_keeps_the_states_its_call_gave() -> None:
    system = RecordingSystem(B_ERRORED, BOTH_HERE)
    should_stop = stop_once(lambda: len(system.cases_sent) == 2)

    collected = collect_responses(plan_with(), system, should_stop)

    assert states(collected, 1, "case-1") == [SUCCEEDED, ERRORED]
    assert states(collected, 1, "case-2") == [SUCCEEDED, SUCCEEDED]
    assert collected.case_statuses[1, "case-2"] is COMPLETED


def test_a_stop_check_that_is_true_from_the_start_sends_no_case() -> None:
    system = RecordingSystem(BOTH_HERE)

    collected = collect_responses(plan_with(), system, lambda: True)

    assert system.cases_sent == []
    assert {response.state for response in collected.responses.values()} == {NOT_REACHED}


def test_a_stop_is_final_even_when_the_stop_check_later_says_otherwise() -> None:
    system = RecordingSystem(BOTH_HERE)
    answers = iter([False, True, False, False, False, False])

    collected = collect_responses(plan_with(), system, lambda: next(answers))

    assert system.cases_sent == ["case-1"]
    assert states(collected, 2, "case-3") == [NOT_REACHED, NOT_REACHED]


def test_a_failed_call_is_sent_again_until_an_attempt_has_no_failure() -> None:
    system = RecordingSystem(A_ERRORED, B_ERRORED, BOTH_HERE)

    collected = collect_responses(plan_with(retries=5, runs=1), system, never_stop)

    assert system.cases_sent == ["case-1"] * 3 + ["case-2", "case-3"]
    assert states(collected, 1, "case-1") == [SUCCEEDED, SUCCEEDED]


def test_a_call_that_keeps_failing_is_sent_again_only_as_often_as_the_retries() -> None:
    system = RecordingSystem(A_ERRORED)

    collected = collect_responses(plan_with(retries=2, runs=1), system, never_stop)

    assert system.cases_sent == [case_id for case_id in CASE_IDS for _ in range(3)]
    assert states(collected, 1, "case-1") == [ERRORED, SUCCEEDED]


def test_the_last_attempt_is_kept_so_a_response_that_succeeded_can_end_as_a_failure() -> (
    None
):
    system = RecordingSystem(B_ERRORED, A_ERRORED, BOTH_HERE)

    collected = collect_responses(plan_with(retries=1, runs=1), system, never_stop)

    assert system.cases_sent[:2] == ["case-1", "case-1"]
    assert states(collected, 1, "case-1") == [ERRORED, SUCCEEDED]


def test_a_call_whose_responses_succeeded_or_were_skipped_is_not_sent_again() -> None:
    system = RecordingSystem({"b": Here(2)})

    collected = collect_responses(plan_with(retries=3, runs=1), system, never_stop)

    assert system.cases_sent == list(CASE_IDS)
    assert states(collected, 1, "case-1") == [SKIPPED, SUCCEEDED]


def test_a_failed_call_is_not_sent_again_once_the_read_is_stopped() -> None:
    system = RecordingSystem(A_ERRORED)
    should_stop = stop_once(lambda: len(system.cases_sent) == 1)

    collected = collect_responses(plan_with(retries=3, runs=1), system, should_stop)

    assert system.cases_sent == ["case-1"]
    assert states(collected, 1, "case-1") == [ERRORED, SUCCEEDED]
    assert states(collected, 1, "case-2") == [NOT_REACHED, NOT_REACHED]


def test_a_call_that_raises_gives_errored_to_every_response_and_is_sent_again() -> None:
    cases_sent: list[str] = []

    def system(case: Case) -> object:
        cases_sent.append(case.id)
        if case.id == "case-2":
            raise RuntimeError("the system broke")
        return BOTH_HERE

    collected = collect_responses(plan_with(retries=1, runs=1), system, never_stop)

    assert cases_sent == ["case-1", "case-2", "case-2", "case-3"]
    assert states(collected, 1, "case-2") == [ERRORED, ERRORED]
    assert collected.case_statuses[1, "case-2"] is STARTED_NOT_COMPLETED
    assert states(collected, 1, "case-3") == [SUCCEEDED, SUCCEEDED]


def test_a_call_that_passes_its_time_out_is_not_returned_and_the_read_goes_on() -> None:
    release = Event()

    def system(case: Case) -> object:
        if case.id == "case-1":
            release.wait(LONG_TIME_OUT_SECONDS)
        return BOTH_HERE

    plan = plan_with(runs=1, time_out_seconds=0.05)
    collected = collect_responses(plan, system, never_stop)
    release.set()

    timed_out = [
        collected.responses[ResponseAddress(1, "case-1", name)] for name in NAMES
    ]
    assert [(r.state, r.kind) for r in timed_out] == [(NOT_RETURNED, "time-out")] * 2
    assert collected.case_statuses[1, "case-1"] is STARTED_NOT_COMPLETED
    assert states(collected, 1, "case-2") == [SUCCEEDED, SUCCEEDED]


def test_what_was_collected_cannot_be_replaced() -> None:
    system = RecordingSystem(BOTH_HERE)
    collected = collect_responses(plan_with(runs=1), system, never_stop)

    assert not isinstance(collected.responses, MutableMapping)
    assert not isinstance(collected.case_statuses, MutableMapping)
