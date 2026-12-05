"""The built check of an answer: an entailment model says whether it gives the expected.

The model's packages are not installed with the harness. `uv sync --group entailment`
installs them, and the first use downloads the model's weights.
"""

import importlib
from collections.abc import Callable

from example.end_result_correctness_eval import AnswerMatches

ENTAILMENT_MODEL = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
# Pinned, so that a later change to the model cannot change a read's numbers.
ENTAILMENT_MODEL_REVISION = "6f5cf0a2b59cabb106aca4c287eed12e357e90eb"
ENTAILMENT_THRESHOLD = 0.5

# It is given a premise and a hypothesis, and returns the probability, from 0 to 1,
# that the premise entails the hypothesis.
EntailmentScore = Callable[[str, str], float]


def answer_is_entailed(entailment_score: EntailmentScore) -> AnswerMatches:
    """An answer is right when it entails the expected answer.

    One direction only: an answer that says more than the expected one is still right,
    and an answer that says less, or something else, is not.
    """

    def answer_matches(expected_answer: str, given_answer: str) -> bool:
        score = entailment_score(given_answer, expected_answer)
        return score >= ENTAILMENT_THRESHOLD

    return answer_matches


def load_entailment_model() -> EntailmentScore:
    """Load the entailment model, on the CPU, and give its score as a function."""
    try:
        # Imported by name because the package is in an optional group: the harness,
        # its checks and its tests run without it.
        transformers = importlib.import_module("transformers")
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "the entailment model's packages are not installed: "
            "run `uv sync --group entailment`"
        ) from error
    classify = transformers.pipeline(
        "text-classification",
        model=ENTAILMENT_MODEL,
        revision=ENTAILMENT_MODEL_REVISION,
        device="cpu",
    )

    def entailment_score(premise: str, hypothesis: str) -> float:
        # `top_k=None` gives the score of every label, not only the highest.
        scores = classify({"text": premise, "text_pair": hypothesis}, top_k=None)
        return next(s["score"] for s in scores if s["label"] == "entailment")

    return entailment_score
