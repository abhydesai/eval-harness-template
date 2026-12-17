"""The check of a cited sentence: an entailment model says if its passages give it."""

from collections.abc import Callable

from example.answer_is_entailed import ENTAILMENT_THRESHOLD, EntailmentScore

# It is given the text of the passages a sentence cites and the sentence without its
# markers, and says whether the passages support the sentence.
SentenceIsSupported = Callable[[str, str], bool]


def sentence_is_supported(entailment_score: EntailmentScore) -> SentenceIsSupported:
    """A sentence is supported when its passages entail it."""

    def is_supported(passages: str, sentence: str) -> bool:
        return entailment_score(passages, sentence) >= ENTAILMENT_THRESHOLD

    return is_supported


def keeping_its_results(entailment_score: EntailmentScore) -> EntailmentScore:
    """Ask the model once for each premise and hypothesis, and keep what it said.

    Two metrics of one eval score the same sentences, and the model is slow. Its score
    depends on the two texts alone, so a kept score is right in a later read too.
    """
    kept: dict[tuple[str, str], float] = {}

    def kept_score(premise: str, hypothesis: str) -> float:
        if (premise, hypothesis) not in kept:
            kept[premise, hypothesis] = entailment_score(premise, hypothesis)
        return kept[premise, hypothesis]

    return kept_score
