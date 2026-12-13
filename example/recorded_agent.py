"""The example's tasks, the agent's recorded outputs, and the system that replays them."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from eval_harness.eval_definition import Case
from eval_harness.swap_points import SystemUnderTest

# Made-up tasks, with outputs written by hand in the shape of an agent's log.
RECORDS_FILE = Path(__file__).with_name("recorded_agent_outputs.json")


@dataclass(frozen=True)
class AgentTask:
    """One task for the agent: what was expected of it, and what it returned."""

    id: str
    question: str
    expected_tool_calls: tuple[object, ...]  # each a tool's name and its parameters
    expected_answer: str | None  # none when the agent is expected to give no answer
    recorded_output: object


def load_agent_tasks(records_file: Path = RECORDS_FILE) -> tuple[AgentTask, ...]:
    """Read the tasks and their recorded outputs from the example's file."""
    with records_file.open(encoding="utf-8") as file:
        records = json.load(file)
    return tuple(
        AgentTask(
            id=record["id"],
            question=record["question"],
            expected_tool_calls=tuple(record["expected_tool_calls"]),
            expected_answer=record["expected_answer"],
            recorded_output=record["recorded_output"],
        )
        for record in records
    )


def cases_of(
    tasks: Sequence[AgentTask], expected_of: Callable[[AgentTask], object]
) -> tuple[Case, ...]:
    """Give one case per task: its id, its question as the input, and what is expected.

    Each eval says which part of a task it expects: the tool calls, or the answer.
    """
    return tuple(
        Case(task.id, input=task.question, expected=expected_of(task)) for task in tasks
    )


def replay_recorded_outputs(tasks: Sequence[AgentTask]) -> SystemUnderTest:
    """The example's system under test: it returns the output recorded for a case.

    A live agent takes its place: a function that sends the case's question to the
    agent and returns its output in the same shape.
    """
    recorded = {task.id: task.recorded_output for task in tasks}
    return lambda case: recorded[case.id]


def agent_finished(recorded_output: object) -> bool:
    """Say whether the agent's process ran to its end, as its output records."""
    return isinstance(recorded_output, dict) and recorded_output.get("finished") is True
