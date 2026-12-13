"""The eval of the agent's tool calls: do they match the calls each task expects.

It has one metric over all the tasks, and one metric for each tool a task expects.
"""

from collections.abc import Sequence

from eval_harness.eval_definition import (
    Bar,
    Compared,
    Direction,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    PlanObservations,
    ReportedError,
    ResponseSpec,
    Score,
    WrongShape,
    at_least_complete_observations,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import Observation, Response, ResponseState
from example.recorded_agent import AgentTask, agent_finished, cases_of

TOOL_CALLS = "tool_calls"

# A tool is expected by one to three of the example's tasks, so a tool's metric gives a
# number when half of them are Complete, and has no target.
FLOOR_OF_A_TOOL = 0.5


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
    """Build the eval: the share of tasks whose tool calls match, and one per tool."""
    return Eval(
        name="tool call accuracy",
        cases=cases_of(tasks, lambda task: list(task.expected_tool_calls)),
        runs=1,
        responses=(ResponseSpec(TOOL_CALLS, read_tool_calls),),
        process_completed=agent_finished,
        metrics=(
            Metric(
                name="tool calls that match",
                plan_observations=one_observation_per_case_per_run([TOOL_CALLS]),
                scorer=_calls_match,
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
            *(_metric_of_a_tool(tool) for tool in _expected_tools(tasks)),
        ),
    )


def _calls_match(complete_observation: Observation) -> Score:
    # Each observation gathers the one response this eval names, of one case.
    (response,) = complete_observation.responses.values()
    (expected_calls,) = complete_observation.expected.values()
    return _score_of_calls(_calls_made(response), expected_calls)


def _calls_made(response: Response) -> object:
    # Skipped: the agent finished and reported no tool calls, so it made none.
    return [] if response.state is ResponseState.SKIPPED else response.value


def _score_of_calls(calls: object, expected_calls: object) -> Score:
    """Give 1 for the same calls in the same order with the same parameters."""
    if calls == expected_calls:
        return Score(1.0)
    made, expected = _number_of(calls), _number_of(expected_calls)
    if made != expected:
        return Score(0.0, f"{made} calls made, {expected} expected")
    return Score(0.0, "a call differs from the expected one")


def _number_of(calls: object) -> int:
    return len(calls) if isinstance(calls, list) else 0


def _metric_of_a_tool(tool: str) -> Metric:
    """Of the tasks that expect the tool, the share whose calls to it match."""

    def calls_to_the_tool_match(complete_observation: Observation) -> Score:
        (response,) = complete_observation.responses.values()
        (expected_calls,) = complete_observation.expected.values()
        # Calls to other tools are left out on both sides, the unneeded ones too.
        return _score_of_calls(
            _calls_to(tool, _calls_made(response)), _calls_to(tool, expected_calls)
        )

    return Metric(
        name=f"calls to {tool} that match",
        plan_observations=_one_observation_per_run_where_expected(tool),
        scorer=calls_to_the_tool_match,
        completeness_floor=FLOOR_OF_A_TOOL,
    )


def _one_observation_per_run_where_expected(tool: str) -> PlanObservations:
    """Plan one observation per run for the cases that expect a call to the tool."""
    plan = one_observation_per_case_per_run([TOOL_CALLS])
    return lambda cases, runs: plan(
        [case for case in cases if _calls_to(tool, case.expected)], runs
    )


def _expected_tools(tasks: Sequence[AgentTask]) -> tuple[str, ...]:
    """Every tool a task expects, once, in the order the tasks first name them."""
    tools: dict[str, None] = {}
    for task in tasks:
        for call in task.expected_tool_calls:
            if isinstance(call, dict) and isinstance(call.get("tool"), str):
                tools[call["tool"]] = None
    return tuple(tools)


def _calls_to(tool: str, calls: object) -> list[object]:
    """Keep the calls made to one tool, in their order."""
    if not isinstance(calls, (list, tuple)):
        return []
    return [call for call in calls if isinstance(call, dict) and call.get("tool") == tool]
