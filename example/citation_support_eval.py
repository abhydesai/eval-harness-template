"""The eval of a RAG application's citations: do the cited passages support the answer."""

from collections.abc import Sequence
from typing import cast

from eval_harness.eval_definition import (
    Bar,
    Compared,
    Direction,
    Eval,
    Finding,
    Here,
    Metric,
    NotHere,
    Reader,
    ResponseSpec,
    Score,
    Scorer,
    WrongShape,
    at_least_complete_observations,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import Observation
from example.recorded_rag_application import (
    RagRecord,
    application_answered,
    cases_of_records,
)
from example.sentence_is_supported import SentenceIsSupported
from example.split_cited_sentences import (
    Sentence,
    SplitIntoSentences,
    split_at_sentence_ends,
)

ANSWER_WITH_PASSAGES = "answer_with_passages"

NO_CITED_SENTENCE = "no sentence carries a citation"


def read_cited_answer(split: SplitIntoSentences) -> Reader:
    """Build the reader: the answer's sentences with their markers, and the passages.

    The value is `{"sentences": [...], "passages": {"1": text}}`, the passages by their
    number as text, so that it is a JSON value.
    """

    def read(recorded_output: object) -> Finding:
        if not isinstance(recorded_output, dict) or "answer" not in recorded_output:
            return NotHere()
        answer = recorded_output["answer"]
        if not isinstance(answer, str):
            return WrongShape("the answer is not text")
        if not answer.strip():
            return WrongShape("the answer is empty")
        passages = _passages_by_number(recorded_output.get("passages"))
        if passages is None:
            return WrongShape("the passages are not numbers with texts, each number once")
        sentences = split(answer)
        if not sentences:
            return WrongShape("the answer has no sentence")
        cited = {marker for sentence in sentences for marker in sentence["markers"]}
        if any(str(marker) not in passages for marker in cited):
            return WrongShape("a marker cites a passage that was not shown")
        return Here({"sentences": sentences, "passages": passages})

    return read


def _passages_by_number(passages: object) -> dict[str, str] | None:
    """Give each passage's text by its number as text, or none for another shape."""
    if not isinstance(passages, list):
        return None
    by_number: dict[str, str] = {}
    for passage in passages:
        if not isinstance(passage, dict):
            return None
        number, text = passage.get("number"), passage.get("text")
        # `type`, because true is an `int` to `isinstance`.
        if type(number) is not int or not isinstance(text, str):
            return None
        if str(number) in by_number:
            return None
        by_number[str(number)] = text
    return by_number


def citation_support_eval(
    records: Sequence[RagRecord],
    is_supported: SentenceIsSupported,
    split: SplitIntoSentences = split_at_sentence_ends,
) -> Eval:
    """Build the eval: three metrics, each with one observation per answer.

    A cited sentence is a sentence with one marker or more. The first metric scores an
    answer by the share of its cited sentences that their passages support, the second
    gives 1 only to an answer whose share is 1, and the third scores an answer by the
    share of its sentences that are cited.
    """

    def share_supported(complete_observation: Observation) -> Score:
        sentences, passages = _sentences_and_passages(complete_observation)
        cited = [sentence for sentence in sentences if sentence["markers"]]
        if not cited:
            # Nothing in the answer is shown to rest on a passage.
            return Score(0.0, NO_CITED_SENTENCE)
        not_supported = [
            sentence["text"]
            for sentence in cited
            if not is_supported(_cited_text(sentence, passages), sentence["text"])
        ]
        if not not_supported:
            return Score(1.0)
        quoted = " ".join(f'"{text}"' for text in not_supported)
        share = (len(cited) - len(not_supported)) / len(cited)
        return Score(share, f"not supported: {quoted}")

    def share_cited(complete_observation: Observation) -> float:
        sentences, _passages = _sentences_and_passages(complete_observation)
        return sum(bool(sentence["markers"]) for sentence in sentences) / len(sentences)

    plan = one_observation_per_case_per_run([ANSWER_WITH_PASSAGES])
    return Eval(
        name="citation support",
        cases=cases_of_records(records),
        runs=1,
        responses=(ResponseSpec(ANSWER_WITH_PASSAGES, read_cited_answer(split)),),
        # An output with no answer is not completed, so an answer that is not there
        # is Not reached and never Skipped. Every Complete observation holds an answer.
        process_completed=application_answered,
        metrics=(
            Metric(
                name="cited sentences that are supported",
                plan_observations=plan,
                scorer=share_supported,
                completeness_floor=0.8,
                bar=Bar(
                    target=0.8,
                    compared=Compared.NUMBER,
                    direction=Direction.AT_OR_ABOVE,
                    words_when_met="at or above the target of 0.8",
                    words_when_not_met="below the target of 0.8",
                    criteria=(at_least_complete_observations(5),),
                ),
            ),
            Metric(
                name="answers with every cited sentence supported",
                plan_observations=plan,
                scorer=all_or_nothing(share_supported),
                completeness_floor=0.8,
            ),
            Metric(
                name="sentences that carry a citation",
                plan_observations=plan,
                scorer=share_cited,
                completeness_floor=0.8,
            ),
        ),
    )


def all_or_nothing(scorer: Scorer) -> Scorer:
    """Turn a scorer into one that gives 1 for its full score and 0 for any other.

    The scores are then all 0 or 1, so a comparison of two reads lists the answers
    that went from fail to pass and back, and tests the change. The reason is kept.
    """

    def scored(complete_observation: Observation) -> Score:
        score = scorer(complete_observation)
        if not isinstance(score, Score):
            score = Score(float(score))
        return Score(1.0 if score.number == 1.0 else 0.0, score.reason)

    return scored


def _sentences_and_passages(
    complete_observation: Observation,
) -> tuple[list[Sentence], dict[str, str]]:
    # Each observation gathers the one response this eval names, of one case, and its
    # value is what `read_cited_answer` gave.
    (response,) = complete_observation.responses.values()
    value = cast(dict, response.value)
    return value["sentences"], value["passages"]


def _cited_text(sentence: Sentence, passages: dict[str, str]) -> str:
    """Give the texts of the passages a sentence cites, in the order of their numbers."""
    return " ".join(passages[str(marker)] for marker in sentence["markers"])
