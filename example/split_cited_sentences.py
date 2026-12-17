"""An answer's text split into sentences, each with the citation markers it carries."""

import re
from collections.abc import Callable
from typing import TypedDict


class Sentence(TypedDict):
    """One sentence of an answer. A dict, so that it is a JSON value in a saved read."""

    text: str  # without its markers
    markers: list[int]  # the numbers of the passages it cites, each once, rising


# A swap point of the example. It is given an answer's text and returns its sentences
# in order.
SplitIntoSentences = Callable[[str], list[Sentence]]

# A citation marker such as "[1]", with the white space before it, so that removing a
# marker leaves no gap in the sentence.
_MARKER = re.compile(r"\s*\[(\d+)\]")
# The end of a sentence, with the markers that follow it: they cite the sentence that
# ended, as in "Loans last 21 days. [1]".
_SENTENCE_END = re.compile(r"[.!?](?:\s*\[\d+\])*(?=\s|$)")


def split_at_sentence_ends(answer: str) -> list[Sentence]:
    """Split an answer at each full stop, "!" or "?" that ends a sentence.

    An end is followed, after any markers, by white space or the end of the text.

    It is a plain rule, and not every case of English: a full stop inside a number, as in
    "9.30", is not an end, and a short form with a space after it, such as "e.g. ", is
    taken as one. A splitter of a language library takes its place where that matters.
    """
    pieces = []
    start = 0
    for end in _SENTENCE_END.finditer(answer):
        pieces.append(answer[start : end.end()])
        start = end.end()
    pieces.append(answer[start:])
    sentences = [_sentence_of(piece) for piece in pieces]
    return [sentence for sentence in sentences if sentence["text"]]


def _sentence_of(piece: str) -> Sentence:
    markers = sorted({int(number) for number in _MARKER.findall(piece)})
    return Sentence(text=_MARKER.sub("", piece).strip(), markers=markers)
