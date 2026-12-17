"""Rule 38: the eval of the example's judge against labels a person gave."""

from dataclasses import replace

import pytest

from eval_harness.eval_definition import Case, Here, NotHere, WrongShape
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    Outcome,
    Response,
    ResponseAddress,
    ResponseState,
)
from eval_harness.run_read import ReadReport, run_read
from eval_harness.save_read_report import read_report_from_json, read_report_to_json
from eval_harness.swap_points import ReadSettings
from example.judge_agreement_eval import (
    ANSWER_PAIRS,
    Judge,
    LabelledPair,
    cohens_kappa,
    judge_agreement_eval,
    judge_as_the_system,
    load_labelled_pairs,
    read_verdict,
)

SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
PAIRS = load_labelled_pairs()

# The two pairs the made-up judge gets wrong: it fails a right answer that says more
# than the expected one, and passes a wrong answer that says less.
RIGHT_AND_JUDGED_WRONG = "fare-with-more-detail"
WRONG_AND_JUDGED_RIGHT = "weather-without-the-degrees"


def judge_wrong_on_two_pairs(expected_answer: str, given_answer: str) -> bool:
    """Stands in for the entailment model: the person's label, but for two pairs."""
    (pair,) = (
        pair
        for pair in PAIRS
        if (pair.first, pair.second) == (expected_answer, given_answer)
    )
    if pair.id in (RIGHT_AND_JUDGED_WRONG, WRONG_AND_JUDGED_RIGHT):
        return not pair.label
    return pair.label


def read_of_the_judge(
    judge: Judge = judge_wrong_on_two_pairs,
    pairs: tuple[LabelledPair, ...] = PAIRS,
) -> ReadReport:
    return run_read(judge_agreement_eval(pairs), judge_as_the_system(judge), SETTINGS)


def test_the_file_holds_six_pairs_of_each_label() -> None:
    assert [pair.label for pair in PAIRS].count(True) == 6
    assert len(PAIRS) == len({pair.id for pair in PAIRS}) == 12


def test_the_read_gives_the_rates_and_the_kappa_worked_out_by_hand() -> None:
    positive, negative, kappa = read_of_the_judge().metric_reports

    # Each rate is over the six pairs of its label, and the judge misses one of them.
    assert (positive.metric_name, positive.planned_count) == ("true positive rate", 6)
    assert (negative.metric_name, negative.planned_count) == ("true negative rate", 6)
    assert positive.number == negative.number == pytest.approx(5 / 6)
    assert positive.score_reasons == {
        f"{RIGHT_AND_JUDGED_WRONG}, run 1": "judged wrong, labelled right"
    }
    assert negative.score_reasons == {
        f"{WRONG_AND_JUDGED_RIGHT}, run 1": "judged right, labelled wrong"
    }
    assert (positive.bar_met, negative.bar_met) == (True, True)
    # The verdict is the label in 10 of 12 pairs. The judge and the person each say
    # right for half, so chance agrees on half: (10/12 - 1/2) / (1 - 1/2).
    assert (kappa.metric_name, kappa.planned_count) == ("Cohen's kappa", 12)
    assert kappa.number == pytest.approx(2 / 3)
    assert kappa.against_target == "at or above the target of 0.6"
    assert kappa.scores == {}


def observation_of(verdict: bool, label: bool, number: int) -> Observation:
    address = ResponseAddress(1, f"pair {number}", "verdict")
    return Observation(
        id=f"pair {number}",
        state=ObservationState.COMPLETE,
        responses={address: Response(address, ResponseState.SUCCEEDED, verdict)},
        failure_states=frozenset(),
        expected={f"pair {number}": label},
    )


@pytest.mark.parametrize(
    ("verdicts_and_labels", "kappa"),
    [
        ([(True, True), (False, False)], 1.0),
        ([(True, False), (False, True)], -1.0),
        # Half the verdicts agree, as chance would with two even judges.
        ([(True, True), (True, False), (False, True), (False, False)], 0.0),
        # Three of four agree. The judge says right for 3/4 and the person for 1/2,
        # so chance agrees on 1/2: (3/4 - 1/2) / (1 - 1/2).
        ([(True, True), (True, True), (True, False), (False, False)], 0.5),
        # The judge says right for 4/5 and the person for 2/5, so chance agrees on
        # 8/25 + 3/25: (3/5 - 11/25) / (1 - 11/25).
        ([(True, True)] * 2 + [(True, False)] * 2 + [(False, False)], 2 / 7),
    ],
)
def test_kappa_is_the_agreement_beyond_chance(
    verdicts_and_labels: list[tuple[bool, bool]], kappa: float
) -> None:
    observations = [
        observation_of(verdict, label, number)
        for number, (verdict, label) in enumerate(verdicts_and_labels)
    ]

    assert cohens_kappa(observations).number == pytest.approx(kappa)


def test_a_kappa_equal_to_the_target_is_not_just_below_it() -> None:
    # 18 pairs with uneven labels: 16 agree, and chance agrees on 234 of 324.
    verdicts_and_labels = (
        [(True, True)] * 2 + [(False, False)] * 14 + [(True, False), (False, True)]
    )
    observations = [
        observation_of(verdict, label, number)
        for number, (verdict, label) in enumerate(verdicts_and_labels)
    ]

    assert cohens_kappa(observations).number == 0.6


def test_a_judge_that_returns_no_verdict_leaves_every_pair_not_reached() -> None:
    report = run_read(judge_agreement_eval(PAIRS), lambda case: None, SETTINGS)

    kappa = report.metric_reports[2]
    assert kappa.response_failures[ResponseState.NOT_REACHED] == 12
    assert (kappa.outcome, kappa.complete_count) == (Outcome.INELIGIBLE, 0)


def test_kappa_is_not_qualified_when_the_complete_pairs_have_one_label() -> None:
    # The judge fails on every pair labelled wrong but one, which is too few to be
    # below the floor, and so the Complete pairs are all labelled right.
    right = [pair for pair in PAIRS if pair.label]
    more_right = [replace(pair, id=f"{pair.id}, again") for pair in right]
    one_wrong = next(pair for pair in PAIRS if not pair.label)

    def fails_on_the_wrong_one(expected_answer: str, given_answer: str) -> bool:
        if given_answer == one_wrong.second:
            raise RuntimeError("down")
        return True

    report = read_of_the_judge(fails_on_the_wrong_one, (*right, *more_right, one_wrong))

    kappa = report.metric_reports[2]
    assert (kappa.outcome, kappa.complete_count) == (Outcome.NOT_QUALIFIED, 12)


def test_the_reader_takes_only_true_or_false_as_a_verdict() -> None:
    assert read_verdict({"verdict": False}) == Here(False)
    assert isinstance(read_verdict({"verdict": "yes"}), WrongShape)
    assert isinstance(read_verdict("yes"), NotHere)


def test_the_read_of_the_judge_is_saved_and_read_back_unchanged() -> None:
    report = read_of_the_judge()

    assert read_report_from_json(read_report_to_json(report)) == report


def test_a_verdict_that_is_not_true_or_false_leaves_its_pair_out_of_the_kappa() -> None:
    label_of = {pair.id: pair.label for pair in PAIRS}

    def judge_that_says_yes_once(case: Case) -> object:
        # The label for every pair but one, which gets text in place of a verdict.
        return {"verdict": "yes" if case.id == "days-reworded" else label_of[case.id]}

    report = run_read(judge_agreement_eval(PAIRS), judge_that_says_yes_once, SETTINGS)

    kappa = report.metric_reports[2]
    assert kappa.response_failures[ResponseState.MALFORMED] == 1
    assert (kappa.degraded.count, kappa.complete_count) == (1, 11)
    # The eleven other pairs all have the verdict of their label.
    assert (kappa.outcome, kappa.number) == (Outcome.EVALUABLE, 1.0)


def test_the_reason_of_a_miss_uses_the_words_of_the_kind_of_pair() -> None:
    kind = replace(ANSWER_PAIRS, words=("supported", "not supported"))
    one_of_each = (
        next(pair for pair in PAIRS if pair.label),
        next(pair for pair in PAIRS if not pair.label),
    )

    report = run_read(
        judge_agreement_eval(one_of_each, kind),
        judge_as_the_system(lambda first, second: False),
        SETTINGS,
    )

    positive = report.metric_reports[0]
    assert list(positive.score_reasons.values()) == [
        "judged not supported, labelled supported"
    ]
