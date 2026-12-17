"""The judge of a cited sentence, and the eval of it against labels a person gave."""

import math

import pytest

from eval_harness.run_read import run_read
from eval_harness.swap_points import ReadSettings
from example.answer_is_entailed import ENTAILMENT_THRESHOLD
from example.judge_agreement_eval import (
    PASSAGE_PAIRS,
    judge_agreement_eval,
    judge_as_the_system,
    load_labelled_pairs,
)
from example.sentence_is_supported import keeping_its_results, sentence_is_supported

SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
PAIRS = load_labelled_pairs(PASSAGE_PAIRS)

# The two pairs the made-up judge gets wrong, one of each label.
SUPPORTED_AND_JUDGED_NOT = "card-fee-from-two-sentences"
NOT_SUPPORTED_AND_JUDGED_SO = "renewal-without-its-condition"


def judge_wrong_on_two_pairs(passage: str, sentence: str) -> bool:
    """Stands in for the entailment model: the person's label, but for two pairs."""
    (pair,) = (pair for pair in PAIRS if (pair.first, pair.second) == (passage, sentence))
    if pair.id in (SUPPORTED_AND_JUDGED_NOT, NOT_SUPPORTED_AND_JUDGED_SO):
        return not pair.label
    return pair.label


def test_the_file_holds_six_passage_pairs_of_each_label() -> None:
    assert [pair.label for pair in PAIRS].count(True) == 6
    assert len(PAIRS) == len({pair.id for pair in PAIRS}) == 12


def test_a_passage_pair_holds_the_passage_first_and_the_sentence_second() -> None:
    # Written out here, and not read from the file, so that swapped keys are noticed.
    pair = next(pair for pair in PAIRS if pair.id == "opening-hours-denied")

    assert pair.first.startswith("The central library opens at 9 in the morning")
    assert pair.second == "The central library is open on Sunday."
    assert pair.label is False


def test_a_sentence_is_supported_at_the_threshold_and_not_below_it() -> None:
    at_the_threshold = sentence_is_supported(lambda *_: ENTAILMENT_THRESHOLD)
    just_below = sentence_is_supported(
        lambda *_: math.nextafter(ENTAILMENT_THRESHOLD, 0.0)
    )

    assert at_the_threshold("a passage", "a sentence") is True
    assert just_below("a passage", "a sentence") is False


def test_the_passages_are_the_premise_and_the_sentence_the_hypothesis() -> None:
    asked: list[tuple[str, str]] = []

    def entailment_score(premise: str, hypothesis: str) -> float:
        asked.append((premise, hypothesis))
        return 1.0

    sentence_is_supported(entailment_score)("the passages", "the sentence")

    assert asked == [("the passages", "the sentence")]


def test_a_kept_result_is_not_asked_for_again() -> None:
    asked: list[tuple[str, str]] = []

    def entailment_score(premise: str, hypothesis: str) -> float:
        asked.append((premise, hypothesis))
        return 0.25 * len(asked)

    kept = keeping_its_results(entailment_score)

    assert kept("one", "two") == kept("one", "two") == 0.25
    # The other direction is another question, so it is asked.
    assert kept("two", "one") == 0.5
    assert asked == [("one", "two"), ("two", "one")]


def test_the_read_of_the_support_judge_gives_the_rates_and_the_kappa() -> None:
    report = run_read(
        judge_agreement_eval(PAIRS, PASSAGE_PAIRS),
        judge_as_the_system(judge_wrong_on_two_pairs),
        SETTINGS,
    )

    assert report.eval_name == "support judge agreement with a person"
    positive, negative, kappa = report.metric_reports
    # Each rate is over the six pairs of its label, and the judge misses one of them.
    assert positive.number == negative.number == pytest.approx(5 / 6)
    assert positive.score_reasons == {
        f"{SUPPORTED_AND_JUDGED_NOT}, run 1": "judged not supported, labelled supported"
    }
    # Ten of twelve agree, and chance agrees on half: (10/12 - 1/2) / (1 - 1/2).
    assert kappa.number == pytest.approx(2 / 3)
