"""A RAG application's recorded outputs, and the system that replays them."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from eval_harness.eval_definition import Case
from eval_harness.swap_points import SystemUnderTest

# Made-up questions on a city library's rules, with outputs written by hand in the
# shape of an application that answers from numbered passages and cites them.
RECORDS_FILE = Path(__file__).with_name("recorded_rag_outputs.json")


@dataclass(frozen=True)
class RagRecord:
    """One question, and what the application returned for it.

    The output holds `answer`, the text with markers such as "[1]"; `passages`, each
    with its `number` and `text`; and `finished`.
    """

    id: str
    question: str
    recorded_output: object


def load_rag_records(records_file: Path = RECORDS_FILE) -> tuple[RagRecord, ...]:
    """Read the questions and their recorded outputs from the example's file."""
    with records_file.open(encoding="utf-8") as file:
        records = json.load(file)
    return tuple(
        RagRecord(record["id"], record["question"], record["recorded_output"])
        for record in records
    )


def cases_of_records(records: Sequence[RagRecord]) -> tuple[Case, ...]:
    """Give one case per record: its id, and its question as the input.

    Nothing is expected of a case: an answer is checked against its own passages.
    """
    return tuple(
        Case(record.id, input=record.question, expected=None) for record in records
    )


def replay_recorded_rag_outputs(records: Sequence[RagRecord]) -> SystemUnderTest:
    """The example's system under test: it returns the output recorded for a case.

    A live application takes its place: a function that sends the case's question to
    the application and returns its answer and passages in the same shape.
    """
    recorded = {record.id: record.recorded_output for record in records}
    return lambda case: recorded[case.id]


def application_answered(recorded_output: object) -> bool:
    """Say whether the application ran to its end and gave an answer."""
    return (
        isinstance(recorded_output, dict)
        and recorded_output.get("finished") is True
        and "answer" in recorded_output
    )
