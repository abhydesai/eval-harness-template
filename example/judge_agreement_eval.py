"""The eval of a judge of the example: does it agree with labels a person gave.

It takes either kind of pair the example's judges are given: two answers, or a passage
and a sentence.
"""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    Criterion,
    Direction,
    Estimate,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    PlanObservations,
    ResponseSpec,
    Score,
    WrongShape,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import Observation
from eval_harness.swap_points import SystemUnderTest

VERDICT = "verdict"

# The judge of either kind of pair. It is given the two texts of a pair, in the order
# of the kind's keys, and says true or false.
Judge = Callable[[str, str], bool]


@dataclass(frozen=True)
class KindOfPair:
    """What differs between the kinds of pair: the name, the file and the words."""

    eval_name: str
    labels_file: Path
    keys: tuple[str, str, str]  # of the first text, the second text and the label
    words: tuple[str, str]  # the label in words, for true and for false


# Made-up pairs of an expected answer and a given answer, each labelled by hand.
ANSWER_PAIRS = KindOfPair(
    eval_name="judge agreement with a person",
    labels_file=Path(__file__).with_name("labelled_answer_pairs.json"),
    keys=("expected_answer", "given_answer", "right"),
    words=("right", "wrong"),
)

# Made-up pairs of a passage and a sentence, each labelled supported or not by hand.
PASSAGE_PAIRS = KindOfPair(
    eval_name="support judge agreement with a person",
    labels_file=Path(__file__).with_name("labelled_passage_pairs.json"),
    keys=("passage", "sentence", "supported"),
    words=("supported", "not supported"),
)


@dataclass(frozen=True)
class TextPair:
    """The input of a case: the two texts the judge is given."""

    first: str
    second: str


@dataclass(frozen=True)
class LabelledPair:
    """The two texts of a pair, and the label a person gave it."""

    id: str
    first: str
    second: str
    label: bool


def load_labelled_pairs(kind: KindOfPair = ANSWER_PAIRS) -> tuple[LabelledPair, ...]:
    """Read the pairs of a kind and their labels from its file."""
    with kind.labels_file.open(encoding="utf-8") as file:
        records = json.load(file)
    first, second, label = kind.keys
    return tuple(
        LabelledPair(record["id"], record[first], record[second], record[label])
        for record in records
    )


def judge_as_the_system(judge: Judge) -> SystemUnderTest:
    """The system under test of this eval: the judge, given the two texts of a case."""

    def system(case: Case) -> object:
        texts = case.input
        if not isinstance(texts, TextPair):
            # An error of the call, which the harness reads as Errored.
            raise TypeError("the input of a case of this eval is a TextPair")
        return {VERDICT: judge(texts.first, texts.second)}

    return system


def read_verdict(returned: object) -> Finding:
    """Find the judge's verdict in what it returned, as true or false."""
    if not isinstance(returned, dict) or VERDICT not in returned:
        return NotHere()
    if not isinstance(returned[VERDICT], bool):
        return WrongShape("the verdict is not true or false")
    return Here(returned[VERDICT])


def judge_agreement_eval(
    pairs: Sequence[LabelledPair], kind: KindOfPair = ANSWER_PAIRS
) -> Eval:
    """Build the eval: the judge's rate on each label, and its agreement beyond chance.

    A case's input is the two texts, and what it expects is the person's label. The
    judge is given the texts and never the label.
    """
    return Eval(
        name=kind.eval_name,
        cases=tuple(
            Case(pair.id, input=TextPair(pair.first, pair.second), expected=pair.label)
            for pair in pairs
        ),
        runs=1,
        responses=(ResponseSpec(VERDICT, read_verdict),),
        # The judge leaves no verdict out on purpose, so a verdict that is not there
        # is Not reached and never Skipped. Every Complete pair then holds a verdict.
        process_completed=lambda returned: (
            isinstance(returned, dict) and VERDICT in returned
        ),
        metrics=(
            _rate_on_the_pairs_labelled(True, "true positive rate", kind.words),
            _rate_on_the_pairs_labelled(False, "true negative rate", kind.words),
            Metric(
                name="Cohen's kappa",
                plan_observations=one_observation_per_case_per_run([VERDICT]),
                # Kappa is not a mean of scores, so it is a calculation.
                calculate=cohens_kappa,
                completeness_floor=0.8,
                bar=Bar(
                    target=0.6,
                    compared=Compared.NUMBER,
                    direction=Direction.AT_OR_ABOVE,
                    words_when_met="at or above the target of 0.6",
                    words_when_not_met="below the target of 0.6",
                    criteria=(Criterion("pairs of both labels", _has_both_labels),),
                ),
            ),
        ),
    )


def _rate_on_the_pairs_labelled(label: bool, name: str, words: tuple[str, str]) -> Metric:
    """Of the pairs a person labelled so, the share the judge gives the same verdict."""

    def in_words(verdict: object) -> str:
        return words[0] if verdict else words[1]

    def verdict_is_the_label(complete_observation: Observation) -> Score:
        verdict, _label = _verdict_and_label(complete_observation)
        if verdict is label:
            return Score(1.0)
        return Score(0.0, f"judged {in_words(verdict)}, labelled {in_words(label)}")

    return Metric(
        name=name,
        plan_observations=_one_observation_per_run_where_labelled(label),
        scorer=verdict_is_the_label,
        completeness_floor=0.8,
        bar=Bar(
            target=0.8,
            compared=Compared.NUMBER,
            direction=Direction.AT_OR_ABOVE,
            words_when_met="at or above the target of 0.8",
            words_when_not_met="below the target of 0.8",
        ),
    )


def _one_observation_per_run_where_labelled(label: bool) -> PlanObservations:
    """Plan one observation per run for the cases a person gave the label."""
    plan = one_observation_per_case_per_run([VERDICT])
    return lambda cases, runs: plan(
        [case for case in cases if case.expected is label], runs
    )


def _verdict_and_label(complete_observation: Observation) -> tuple[object, object]:
    # Each observation gathers the one response this eval names, of one case.
    (response,) = complete_observation.responses.values()
    (label,) = complete_observation.expected.values()
    return response.value, label


def _has_both_labels(complete_observations: Sequence[Observation]) -> bool:
    labels = {_verdict_and_label(observation)[1] for observation in complete_observations}
    return labels == {True, False}


def cohens_kappa(complete_observations: Sequence[Observation]) -> Estimate:
    """Give the agreement of the verdicts with the labels, beyond what chance gives.

    Kappa is the observed agreement less the agreement by chance, over one less the
    agreement by chance. Chance is two judges who each say true as often as the judge
    and the person do, independently. It is 1 for full agreement and 0 for chance.
    The metric's bar needs pairs of both labels, so chance is never the whole.
    """
    pairs = [_verdict_and_label(observation) for observation in complete_observations]
    count = len(pairs)
    agreed = sum(verdict is label for verdict, label in pairs)
    judged_true = sum(verdict is True for verdict, _label in pairs)
    labelled_true = sum(label is True for _verdict, label in pairs)
    # In whole numbers, with both sides times the square of the count, and one
    # division at the end: a kappa equal to the target is then not just below it.
    by_chance = judged_true * labelled_true + (count - judged_true) * (
        count - labelled_true
    )
    return Estimate((agreed * count - by_chance) / (count * count - by_chance))
