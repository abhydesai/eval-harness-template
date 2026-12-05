"""The eval of the agent's final answers: is each one right for its task."""

from collections.abc import Callable, Sequence

from eval_harness.eval_definition import (
    Bar,
    Compared,
    Direction,
    Estimate,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    ResponseSpec,
    WrongShape,
    at_least_complete_observations,
    one_observation_per_seed_per_run,
)
from eval_harness.measurement_states import Observation, Response, ResponseState
from example.recorded_agent import AgentTask, agent_finished, seeds_of

FINAL_ANSWER = "final_answer"

# A swap point of the example. It is given the expected answer and the agent's answer,
# and says whether the agent's answer is right.
AnswerMatches = Callable[[str, str], bool]


def read_final_answer(recorded_output: object) -> Finding:
    """Find the agent's final answer in its output, as text."""
    if not isinstance(recorded_output, dict):
        return NotHere()
    answer = recorded_output.get(FINAL_ANSWER)
    if answer is None:
        # The harness decides why: Skipped when the agent finished, Not reached if not.
        return NotHere()
    if not isinstance(answer, str) or not answer.strip():
        return WrongShape("the answer is not text")
    return Here(answer)


def end_result_correctness_eval(
    tasks: Sequence[AgentTask], answer_matches: AnswerMatches
) -> Eval:
    """Build the eval: one metric, the share of tasks whose final answer is right."""
    expected_answers = {task.id: task.expected_answer for task in tasks}

    def share_that_are_right(complete_observations: Sequence[Observation]) -> Estimate:
        right = 0
        for observation in complete_observations:
            # Each observation gathers the one response this eval names.
            (response,) = observation.responses.values()
            expected = expected_answers[response.address.seed_id]
            right += _is_right(response, expected, answer_matches)
        return Estimate(right / len(complete_observations))

    return Eval(
        name="end result correctness",
        seeds=seeds_of(tasks),
        runs=1,
        responses=(ResponseSpec(FINAL_ANSWER, read_final_answer),),
        process_completed=agent_finished,
        metrics=(
            Metric(
                name="final answers that are right",
                plan_observations=one_observation_per_seed_per_run([FINAL_ANSWER]),
                calculate=share_that_are_right,
                completeness_floor=0.8,
                bar=Bar(
                    target=0.8,
                    compared=Compared.NUMBER,
                    direction=Direction.AT_OR_ABOVE,
                    words_when_met="at or above the target of 0.8",
                    words_when_not_met="below the target of 0.8",
                    criteria=(at_least_complete_observations(5),),
                ),
            ),
        ),
    )


def _is_right(
    response: Response, expected_answer: str | None, answer_matches: AnswerMatches
) -> bool:
    # A Complete observation's response Succeeded or was Skipped. Skipped: the agent
    # finished and gave no answer, which is right only when the task expects none.
    if response.state is ResponseState.SKIPPED:
        return expected_answer is None
    return (
        expected_answer is not None
        and isinstance(response.value, str)
        and answer_matches(expected_answer, response.value)
    )
