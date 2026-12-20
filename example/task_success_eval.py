"""The eval of whole tasks: the expected tool calls and a right final answer together.

Its metric gathers two responses of a case into one observation. The observation is
Complete only when both can be used, so a task whose calls cannot be read is not scored
here, even when its answer is right.
"""

from collections.abc import Sequence

from eval_harness.eval_definition import (
    Eval,
    Metric,
    ResponseSpec,
    Score,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import Observation
from example.end_result_correctness_eval import (
    FINAL_ANSWER,
    AnswerMatches,
    read_final_answer,
    score_of_answer,
)
from example.recorded_agent import AgentTask, agent_finished, cases_of
from example.tool_call_accuracy_eval import (
    TOOL_CALLS,
    calls_made,
    read_tool_calls,
    score_of_calls,
)


def task_success_eval(tasks: Sequence[AgentTask], answer_matches: AnswerMatches) -> Eval:
    """Build the eval: the share of tasks with the expected calls and a right answer."""

    def task_is_done_right(complete_observation: Observation) -> Score:
        # Each observation gathers the two responses of one case, found by name.
        by_name = {
            address.name: response
            for address, response in complete_observation.responses.items()
        }
        (expected,) = complete_observation.expected.values()
        expected_calls, expected_answer = _calls_and_answer(expected)
        of_calls = score_of_calls(calls_made(by_name[TOOL_CALLS]), expected_calls)
        of_answer = score_of_answer(
            by_name[FINAL_ANSWER], expected_answer, answer_matches
        )
        reasons = [score.reason for score in (of_calls, of_answer) if score.reason]
        # Right only when both are: the lower of the two scores.
        return Score(min(of_calls.number, of_answer.number), "; ".join(reasons) or None)

    return Eval(
        name="task success",
        # A case expects two things here, each under the name of its response.
        cases=cases_of(
            tasks,
            lambda task: {
                TOOL_CALLS: list(task.expected_tool_calls),
                FINAL_ANSWER: task.expected_answer,
            },
        ),
        runs=1,
        responses=(
            ResponseSpec(TOOL_CALLS, read_tool_calls),
            ResponseSpec(FINAL_ANSWER, read_final_answer),
        ),
        process_completed=agent_finished,
        metrics=(
            Metric(
                name="tasks with the expected calls and a right answer",
                plan_observations=one_observation_per_case_per_run(
                    [TOOL_CALLS, FINAL_ANSWER]
                ),
                scorer=task_is_done_right,
                # The same floor as the eval of the tool calls, and no target: the two
                # evals of one response each hold the targets.
                completeness_floor=0.7,
            ),
        ),
    )


def _calls_and_answer(expected: object) -> tuple[object, object]:
    """Give the two things a case of this eval expects: its tool calls and its answer."""
    if not isinstance(expected, dict):
        raise TypeError("a case of this eval expects its tool calls and its answer")
    return expected[TOOL_CALLS], expected[FINAL_ANSWER]
