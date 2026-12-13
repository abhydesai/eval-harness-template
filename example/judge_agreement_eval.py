"""The eval of the example's judge: does it agree with labels a person gave."""

import json
from collections.abc import Sequence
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
from example.end_result_correctness_eval import AnswerMatches

# Made-up pairs of an expected answer and a given answer, each labelled by hand.
LABELS_FILE = Path(__file__).with_name("labelled_answer_pairs.json")

VERDICT = "verdict"


@dataclass(frozen=True)
class AnswerPair:
    """The input of a case: the two answers the judge is given."""

    expected_answer: str
    given_answer: str


@dataclass(frozen=True)
class LabelledPair:
    """An expected answer, a given answer, and whether a person says it is right."""

    id: str
    expected_answer: str
    given_answer: str
    right: bool


def load_labelled_pairs(labels_file: Path = LABELS_FILE) -> tuple[LabelledPair, ...]:
    """Read the pairs and their labels from the example's file."""
    with labels_file.open(encoding="utf-8") as file:
        records = json.load(file)
    return tuple(
        LabelledPair(
            id=record["id"],
            expected_answer=record["expected_answer"],
            given_answer=record["given_answer"],
            right=record["right"],
        )
        for record in records
    )


def judge_as_the_system(answer_matches: AnswerMatches) -> SystemUnderTest:
    """The system under test of this eval: the judge, given the two answers of a case."""

    def system(case: Case) -> object:
        answers = case.input
        if not isinstance(answers, AnswerPair):
            # An error of the call, which the harness reads as Errored.
            raise TypeError("the input of a case of this eval is an AnswerPair")
        return {VERDICT: answer_matches(answers.expected_answer, answers.given_answer)}

    return system


def read_verdict(returned: object) -> Finding:
    """Find the judge's verdict in what it returned, as true or false."""
    if not isinstance(returned, dict) or VERDICT not in returned:
        return NotHere()
    if not isinstance(returned[VERDICT], bool):
        return WrongShape("the verdict is not true or false")
    return Here(returned[VERDICT])


def judge_agreement_eval(pairs: Sequence[LabelledPair]) -> Eval:
    """Build the eval: the judge's rate on each label, and its agreement beyond chance.

    A case's input is the two answers, and what it expects is the person's label. The
    judge is given the answers and never the label.
    """
    return Eval(
        name="judge agreement with a person",
        cases=tuple(
            Case(
                pair.id,
                input=AnswerPair(pair.expected_answer, pair.given_answer),
                expected=pair.right,
            )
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
            _rate_on_the_pairs_labelled(True, "true positive rate"),
            _rate_on_the_pairs_labelled(False, "true negative rate"),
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


def _rate_on_the_pairs_labelled(label: bool, name: str) -> Metric:
    """Of the pairs a person labelled so, the share the judge gives the same verdict."""

    def verdict_is_the_label(complete_observation: Observation) -> Score:
        verdict, _label = _verdict_and_label(complete_observation)
        if verdict is label:
            return Score(1.0)
        return Score(0.0, f"judged {_in_words(verdict)}, labelled {_in_words(label)}")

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


def _in_words(right: object) -> str:
    return "right" if right else "wrong"


def _has_both_labels(complete_observations: Sequence[Observation]) -> bool:
    labels = {_verdict_and_label(observation)[1] for observation in complete_observations}
    return labels == {True, False}


def cohens_kappa(complete_observations: Sequence[Observation]) -> Estimate:
    """Give the agreement of the verdicts with the labels, beyond what chance gives.

    Kappa is the observed agreement less the agreement by chance, over one less the
    agreement by chance. Chance is two judges who each say right as often as the judge
    and the person do, independently. It is 1 for full agreement and 0 for chance.
    The metric's bar needs pairs of both labels, so chance is never the whole.
    """
    pairs = [_verdict_and_label(observation) for observation in complete_observations]
    count = len(pairs)
    agreed = sum(verdict is label for verdict, label in pairs)
    judged_right = sum(verdict is True for verdict, _label in pairs)
    labelled_right = sum(label is True for _verdict, label in pairs)
    # In whole numbers, with both sides times the square of the count, and one
    # division at the end: a kappa equal to the target is then not just below it.
    by_chance = judged_right * labelled_right + (count - judged_right) * (
        count - labelled_right
    )
    return Estimate((agreed * count - by_chance) / (count * count - by_chance))
