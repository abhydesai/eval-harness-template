"""The eval of the agent's tool calls: do they match the calls each task expects."""

from collections.abc import Sequence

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
    ReportedError,
    ResponseSpec,
    WrongShape,
    at_least_complete_observations,
    one_observation_per_seed_per_run,
)
from eval_harness.measurement_states import Observation
from example.recorded_agent import AgentTask, agent_finished, seeds_of

TOOL_CALLS = "tool_calls"


def read_tool_calls(recorded_output: object) -> Finding:
    """Find the agent's tool calls in its output, as tool names with parameters."""
    if not isinstance(recorded_output, dict) or TOOL_CALLS not in recorded_output:
        return NotHere()
    calls = recorded_output[TOOL_CALLS]
    if not isinstance(calls, list):
        return WrongShape("the calls are not a list")
    if not all(_is_a_tool_call(call) for call in calls):
        return WrongShape("a call is not a tool name with parameters")
    if any("error" in call for call in calls):
        return ReportedError("a tool reported an error")
    # An empty list is accepted: the agent made no call, which some tasks expect.
    return Here(
        [{"tool": call["tool"], "parameters": call["parameters"]} for call in calls]
    )


def _is_a_tool_call(call: object) -> bool:
    return (
        isinstance(call, dict)
        and isinstance(call.get("tool"), str)
        and isinstance(call.get("parameters"), dict)
    )


def tool_call_accuracy_eval(tasks: Sequence[AgentTask]) -> Eval:
    """Build the eval: one metric, the share of tasks whose tool calls match."""
    expected_calls = {task.id: list(task.expected_tool_calls) for task in tasks}

    def share_whose_calls_match(complete_observations: Sequence[Observation]) -> Estimate:
        matching = 0
        for observation in complete_observations:
            # Each observation gathers the one response this eval names.
            (response,) = observation.responses.values()
            # The same calls in the same order, each with the same parameters.
            matching += response.value == expected_calls[response.address.seed_id]
        return Estimate(matching / len(complete_observations))

    return Eval(
        name="tool call accuracy",
        seeds=seeds_of(tasks),
        runs=1,
        responses=(ResponseSpec(TOOL_CALLS, read_tool_calls),),
        process_completed=agent_finished,
        metrics=(
            Metric(
                name="tool calls that match",
                plan_observations=one_observation_per_seed_per_run([TOOL_CALLS]),
                calculate=share_whose_calls_match,
                completeness_floor=0.7,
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
