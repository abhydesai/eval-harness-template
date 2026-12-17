"""The recorded outputs of a RAG application, and the system that replays them."""

from example.recorded_rag_application import (
    application_answered,
    cases_of_records,
    load_rag_records,
    replay_recorded_rag_outputs,
)

RECORDS = load_rag_records()


def test_the_file_holds_the_eleven_records() -> None:
    assert [record.id for record in RECORDS] == [
        "every-sentence-supported",
        "one-sentence-supported",
        "one-of-three-not-supported",
        "marker-on-the-wrong-passage",
        "two-passages-for-one-sentence",
        "sentence-with-no-marker",
        "no-sentence-cited",
        "marker-after-the-full-stop",
        "cited-sentence-not-supported",
        "marker-with-no-passage",
        "application-did-not-finish",
    ]


def test_a_record_is_replayed_for_its_case() -> None:
    cases = cases_of_records(RECORDS)
    system = replay_recorded_rag_outputs(RECORDS)

    assert [case.input for case in cases] == [record.question for record in RECORDS]
    assert all(case.expected is None for case in cases)
    assert [system(case) for case in cases] == [
        record.recorded_output for record in RECORDS
    ]


def test_the_application_answered_only_when_it_finished_with_an_answer() -> None:
    assert application_answered({"answer": "Yes [1].", "finished": True})
    assert not application_answered({"answer": "Yes [1].", "finished": False})
    assert not application_answered({"finished": True})
    assert not application_answered("Yes [1].")
