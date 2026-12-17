"""The plain splitter of an answer into sentences, each with its citation markers."""

from example.split_cited_sentences import split_at_sentence_ends

TWO_SENTENCES = [
    {"text": "Loans last 21 days.", "markers": [1]},
    {"text": "Renewals add 7 days.", "markers": [2]},
]


def test_a_marker_before_the_full_stop_belongs_to_its_sentence() -> None:
    answer = "Loans last 21 days [1]. Renewals add 7 days [2]."

    assert split_at_sentence_ends(answer) == TWO_SENTENCES


def test_a_marker_after_the_full_stop_belongs_to_the_sentence_that_ended() -> None:
    answer = "Loans last 21 days. [1] Renewals add 7 days. [2]"

    assert split_at_sentence_ends(answer) == TWO_SENTENCES


def test_a_marker_right_after_the_full_stop_with_no_space_still_ends_the_sentence() -> (
    None
):
    answer = "Loans last 21 days.[1] Renewals add 7 days.[2]"

    assert split_at_sentence_ends(answer) == TWO_SENTENCES


def test_a_sentence_with_two_markers_holds_both_in_rising_order() -> None:
    assert split_at_sentence_ends("A card is free [2][1].") == [
        {"text": "A card is free.", "markers": [1, 2]}
    ]


def test_a_sentence_with_no_marker_has_none() -> None:
    assert split_at_sentence_ends("A card is free. It lasts a year [1].") == [
        {"text": "A card is free.", "markers": []},
        {"text": "It lasts a year.", "markers": [1]},
    ]


def test_a_full_stop_inside_a_number_does_not_end_a_sentence() -> None:
    assert split_at_sentence_ends("The desk opens at 9.30 [1]. It closes at 5 [1].") == [
        {"text": "The desk opens at 9.30.", "markers": [1]},
        {"text": "It closes at 5.", "markers": [1]},
    ]


def test_a_marker_in_the_middle_of_a_sentence_belongs_to_it() -> None:
    answer = "Loans last 21 days [1], and a renewal adds 7 days [2]."

    assert split_at_sentence_ends(answer) == [
        {"text": "Loans last 21 days, and a renewal adds 7 days.", "markers": [1, 2]}
    ]


def test_a_marker_repeated_in_a_sentence_is_counted_once() -> None:
    assert split_at_sentence_ends("A card is free [1], for a year [1].") == [
        {"text": "A card is free, for a year.", "markers": [1]}
    ]


def test_text_after_the_last_sentence_end_is_a_sentence() -> None:
    assert split_at_sentence_ends("Is it free? Yes, for residents [1]") == [
        {"text": "Is it free?", "markers": []},
        {"text": "Yes, for residents", "markers": [1]},
    ]


def test_an_answer_of_white_space_or_markers_alone_has_no_sentence() -> None:
    assert split_at_sentence_ends("  \n") == []
    assert split_at_sentence_ends("[1]") == []
