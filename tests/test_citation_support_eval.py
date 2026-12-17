"""The eval of citation support: the read of the recorded answers, worked out by hand."""

import pytest

from eval_harness.eval_definition import Here, NotHere, Score, WrongShape
from eval_harness.gate_read import gate_read
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    Outcome,
    ResponseState,
)
from eval_harness.run_read import ReadReport, run_read
from eval_harness.save_read_report import read_report_from_json, read_report_to_json
from eval_harness.swap_points import ReadSettings
from example.citation_support_eval import (
    all_or_nothing,
    citation_support_eval,
    read_cited_answer,
)
from example.recorded_rag_application import (
    load_rag_records,
    replay_recorded_rag_outputs,
)
from example.sentence_is_supported import SentenceIsSupported
from example.split_cited_sentences import split_at_sentence_ends

SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
RECORDS = load_rag_records()

# What a person looks for in the passages of each cited sentence of the records. The
# three with words their passages do not hold are the ones judged not supported.
WORDS_A_SENTENCE_NEEDS = {
    "A book is lent for 21 days.": ["21 days"],
    "The loan can be renewed twice, for 7 days each time.": ["renewed twice"],
    "The central library is closed on Sunday.": ["closed on Sunday"],
    "A page in black and white costs 10 cents.": ["10 cents"],
    "A page in colour costs 50 cents.": ["50 cents"],
    "A print job is kept for 48 hours.": ["48 hours"],
    "A library card is free for people who live in the city.": ["free"],
    "People who live outside the city pay 30 dollars a year.": ["30 dollars"],
    "A late book costs 25 cents a day, and never more than 10 dollars for one book.": [
        "25 cents",
        "10 dollars",
    ],
    "Children's books carry no late fee.": ["no late fee"],
    "A study room is booked for up to two hours a day.": ["two hours"],
    "A booking is made at most a week ahead.": ["a week ahead"],
    "A member borrows up to 15 books at a time.": ["15 books"],
    "A child's card allows up to 5 books at a time.": ["child's card"],
    "A book can be left in the drop box when the library is closed.": ["left in the"],
}

# The share of each answered record's cited sentences that a person judges supported.
SUPPORTED_SHARE = {
    "every-sentence-supported": 1.0,
    "one-sentence-supported": 1.0,
    "one-of-three-not-supported": 2 / 3,
    "marker-on-the-wrong-passage": 1 / 2,
    "two-passages-for-one-sentence": 1.0,
    "sentence-with-no-marker": 1.0,
    "no-sentence-cited": 0.0,
    "marker-after-the-full-stop": 1.0,
    "cited-sentence-not-supported": 0.0,
}


def judged_by_hand(passages: str, sentence: str) -> bool:
    """Stands in for the entailment model: the passages hold the words a person needs.

    A sentence the records do not hold raises, so a change to a record is noticed.
    """
    return all(words in passages for words in WORDS_A_SENTENCE_NEEDS[sentence])


def read_of_the_records(is_supported: SentenceIsSupported = judged_by_hand) -> ReadReport:
    return run_read(
        citation_support_eval(RECORDS, is_supported),
        replay_recorded_rag_outputs(RECORDS),
        SETTINGS,
    )


def test_the_read_gives_the_three_numbers_worked_out_by_hand() -> None:
    report = read_of_the_records()

    assert report.eval_name == "citation support"
    supported, every, cited = report.metric_reports
    assert [metric.metric_name for metric in report.metric_reports] == [
        "cited sentences that are supported",
        "answers with every cited sentence supported",
        "sentences that carry a citation",
    ]
    for metric in report.metric_reports:
        # Of the eleven records, one has a marker with no passage and one did not finish.
        assert (metric.planned_count, metric.complete_count) == (11, 9)
        assert metric.outcome is Outcome.EVALUABLE
    # Five answers at 1, one at 2/3, one at 1/2 and two at 0, over nine.
    assert supported.number == pytest.approx(37 / 54)
    assert every.number == pytest.approx(5 / 9)
    assert cited.number == pytest.approx(43 / 54)
    assert (supported.has_bar, every.has_bar, cited.has_bar) == (True, False, False)


def test_each_answer_has_the_score_worked_out_by_hand() -> None:
    supported, every, cited = read_of_the_records().metric_reports

    assert supported.scores == pytest.approx(
        {f"{record}, run 1": share for record, share in SUPPORTED_SHARE.items()}
    )
    assert every.scores == {
        f"{record}, run 1": float(share == 1.0)
        for record, share in SUPPORTED_SHARE.items()
    }
    assert cited.scores["sentence-with-no-marker, run 1"] == pytest.approx(2 / 3)
    assert cited.scores["cited-sentence-not-supported, run 1"] == 0.5
    assert cited.scores["no-sentence-cited, run 1"] == 0.0


def test_the_reasons_name_what_is_not_supported_in_both_support_metrics() -> None:
    supported, every, _cited = read_of_the_records().metric_reports

    reasons = {
        "one-of-three-not-supported, run 1": (
            'not supported: "A print job is kept for 48 hours."'
        ),
        "marker-on-the-wrong-passage, run 1": (
            'not supported: "People who live outside the city pay 30 dollars a year."'
        ),
        "no-sentence-cited, run 1": "no sentence carries a citation",
        "cited-sentence-not-supported, run 1": (
            "not supported: "
            '"A book can be left in the drop box when the library is closed."'
        ),
    }
    assert supported.score_reasons == every.score_reasons == reasons


def test_a_sentence_with_two_passages_is_judged_against_both_in_rising_order() -> None:
    asked: list[tuple[str, str]] = []

    def is_supported(passages: str, sentence: str) -> bool:
        asked.append((passages, sentence))
        return True

    read_of_the_records(is_supported)

    both_passages = (
        "A book returned late costs 25 cents for each day it is late. "
        "The late fee for one book is never more than 10 dollars."
    )
    sentence = (
        "A late book costs 25 cents a day, and never more than 10 dollars for one book."
    )
    assert (both_passages, sentence) in asked


def test_a_marker_with_no_passage_is_malformed_and_an_unfinished_record_not_reached() -> (
    None
):
    report = read_of_the_records()

    states = {
        address.case_id: response.state for address, response in report.responses.items()
    }
    assert states["marker-with-no-passage"] is ResponseState.MALFORMED
    assert states["application-did-not-finish"] is ResponseState.NOT_REACHED
    supported = report.metric_reports[0]
    assert (supported.degraded.count, supported.absent.count) == (1, 1)


def test_all_or_nothing_keeps_the_reason_and_gives_one_only_for_a_full_score() -> None:
    # The scorers given here ignore the observation, so an empty one stands in.
    observation = Observation(
        id="an answer",
        state=ObservationState.COMPLETE,
        responses={},
        failure_states=frozenset(),
        expected={},
    )

    assert all_or_nothing(lambda _: Score(0.99, "nearly"))(observation) == Score(
        0.0, "nearly"
    )
    assert all_or_nothing(lambda _: 1.0)(observation) == Score(1.0)


READ = read_cited_answer(split_at_sentence_ends)
PASSAGES = [{"number": 1, "text": "A card is free."}]


def test_the_reader_gives_the_sentences_and_the_passages_by_number() -> None:
    assert READ({"answer": "It is free [1].", "passages": PASSAGES}) == Here(
        {
            "sentences": [{"text": "It is free.", "markers": [1]}],
            "passages": {"1": "A card is free."},
        }
    )


def test_the_reader_finds_no_answer_in_an_output_without_one() -> None:
    assert READ({"passages": PASSAGES}) == NotHere()
    assert READ("It is free [1].") == NotHere()


@pytest.mark.parametrize(
    "output",
    [
        {"answer": "", "passages": PASSAGES},
        {"answer": "  ", "passages": PASSAGES},
        {"answer": ["It is free [1]."], "passages": PASSAGES},
        {"answer": "It is free [1]."},
        {"answer": "It is free [1].", "passages": {"1": "A card is free."}},
        {"answer": "It is free [1].", "passages": [*PASSAGES, *PASSAGES]},
        {"answer": "It is free [1].", "passages": [{"number": 1, "text": 7}]},
        {"answer": "It is free [1].", "passages": [{"number": "1", "text": "Free."}]},
        {"answer": "It is free [1].", "passages": [{"number": True, "text": "Free."}]},
        {"answer": "It is free [2].", "passages": PASSAGES},
    ],
)
def test_the_reader_takes_an_answer_or_passages_in_another_shape_as_the_wrong_shape(
    output: object,
) -> None:
    assert isinstance(READ(output), WrongShape)


def test_an_empty_answer_has_its_own_reason_apart_from_one_that_is_not_text() -> None:
    assert READ({"answer": " ", "passages": PASSAGES}) == WrongShape(
        "the answer is empty"
    )
    assert READ({"answer": 7, "passages": PASSAGES}) == WrongShape(
        "the answer is not text"
    )


def test_the_read_is_saved_and_read_back_unchanged() -> None:
    report = read_of_the_records()

    assert read_report_from_json(read_report_to_json(report)) == report


def test_the_gate_fails_on_the_first_metric_alone() -> None:
    assert gate_read(read_of_the_records()).reasons == (
        "cited sentences that are supported: below the target of 0.8",
    )
