# Score citation support in a RAG application's answers

Status: in progress

## What and why

A fourth example eval, for applications that answer from retrieved passages and cite
them. It measures whether each cited sentence of an answer is supported by the passages
it cites. The entailment model the example already has is the judge, so an application's
own repo can be evaluated this way without installing the model's packages.

## Spec

### The recorded outputs

`example/recorded_rag_outputs.json` holds about ten records, made up and written by
hand. Each has an id, a question, and the output an application returned: the answer's
text with markers such as `[1]`, the passages it was shown, each with its number and
text, and whether it finished. A function replays them as the system under test, as
`replay_recorded_outputs` does for the agent. A live application takes its place as a
function that returns its output in the same shape.

The records are chosen so that the read shows each score:

- every cited sentence supported
- one cited sentence of several not supported
- a marker on the wrong passage
- a sentence that cites two passages and needs both
- a sentence with no marker beside cited ones
- an answer in which no sentence has a marker
- a marker placed after the full stop

### Sentences and markers

The answer is split into sentences at sentence-ending punctuation. The splitter is a swap
point of the example, and a comment says what the plain one covers. A marker that follows
the end of a sentence belongs to that sentence. A sentence with markers is a cited
sentence. A marker whose number is not among the passages makes the response the wrong
shape.

### The judge

A cited sentence is supported when the entailment model's probability that its passages
entail it is at or above `ENTAILMENT_THRESHOLD`, the threshold the example already uses. The premise is the text of the cited passages, joined
in the order of their numbers when there are several, and the hypothesis is the sentence
without its markers. The model's function is wrapped so that it keeps its result for each
premise and hypothesis, and each pair is judged once.

### The eval

`example/citation_support_eval.py` builds one eval with one response, the answer with
its passages, one run, and one observation per record for each metric.

| Metric | Score of one answer | Number | Floor | Bar |
|---|---|---|---|---|
| Cited sentences that are supported | The share of its cited sentences that are supported | The mean of the scores | 0.8 | At or above 0.8, with at least 5 Complete observations |
| Answers with every cited sentence supported | 1 when the first metric's score is 1, and 0 when it is not | The share of answers | 0.8 | None |
| Sentences that carry a citation | The share of its sentences that are cited | The mean of the scores | 0.8 | None |

The first metric's `Score` gives the unsupported sentences as its reason. The second
metric comes from a small function of the example that turns a scorer into its
all-or-nothing form. An answer with no cited sentence scores 0 on the first two metrics,
with the reason that no sentence carries a citation.

### The check of the judge

`example/labelled_passage_pairs.json` holds about twelve pairs of a passage and a
sentence, each labelled supported or not by hand, half of each label. The judge
agreement eval is changed to take either kind of pair, so the example runs it twice: on
the answer pairs as it does now, and on the passage pairs. Each run gives the true
positive rate, the true negative rate and Cohen's kappa.

### The command and the tests

`python -m example` runs the two new reads after the three it runs now, and gates on all
of them. The tests run every read with a stand-in for the judge, so they need neither the
model's packages nor a download.

### Calls made, to be confirmed

- The floors and the first metric's bar, in the table above, are those of the two evals
  of the agent. The other two metrics have no bar.
- The records hold no answer that the application declined to give. A record without an
  answer is Not reached, as a missing verdict is in the judge agreement eval. Scoring an
  application that declines to answer is not built.

## Plan

| Step | What it holds | Pull requests |
|---|---|---|
| 1 | The judge agreement eval takes either kind of pair; the labelled passage pairs; the support judge and the wrapper that keeps its results; their tests | 1 |
| 2 | The recorded outputs; the splitter; the eval with its three metrics; the two new reads in the command; their tests; the README, `docs/SPEC.md` and `docs/spec/harness.md` | 1 |

Each task below is written test first: write the tests named, see them fail, write the
code, see them pass, run `npm run check`, commit. A commit message says what the commit
does.

### Constraints on every task

- No file of `eval_harness/` changes, and `pyproject.toml` gains no package.
- No test loads the entailment model or uses the network. Each uses a stand-in written
  in the test.
- Every value a reader gives is a JSON value: lists and not tuples, and text keys.
- New tests go in new files. `tests/test_example_reads.py` is near the size limit of
  `docs/agents/STANDARDS.md`.
- Recorded outputs and labelled pairs are made up, about a city library's rules, and
  take nothing from another project.

### Inputs the tests must also cover

| Input | What is expected | Task |
|---|---|---|
| A number with a full stop inside a sentence, as in "9.30" | The sentence is not split there | 4 |
| A marker in the middle of a sentence, and a second at its end | One sentence with both markers | 4 |
| The same marker twice in one sentence | The marker is counted once | 4 |
| Text after the last sentence end, with no full stop | It is a sentence | 4 |
| An answer that is empty, or passages with a repeated number or a text that is not text | The response is the wrong shape | 5 |

### Step 1, branch `check-the-judge-on-passage-pairs`

#### Task 1: the judge agreement eval takes either kind of pair

Files: `example/judge_agreement_eval.py`, `tests/test_judge_agreement_eval.py`,
`example/__main__.py`, `tests/test_example_reads.py` (call sites only).

Interfaces this task produces:

```python
# The judge of either kind of pair: it is given the two texts of a pair.
Judge = Callable[[str, str], bool]

@dataclass(frozen=True)
class KindOfPair:
    eval_name: str
    labels_file: Path
    keys: tuple[str, str, str]  # the first text, the second text and the label
    words: tuple[str, str]  # the label in words, for true and for false

ANSWER_PAIRS = KindOfPair(
    "judge agreement with a person",
    Path(__file__).with_name("labelled_answer_pairs.json"),
    ("expected_answer", "given_answer", "right"),
    ("right", "wrong"),
)

@dataclass(frozen=True)
class TextPair:  # replaces AnswerPair as the input of a case
    first: str
    second: str

@dataclass(frozen=True)
class LabelledPair:
    id: str
    first: str
    second: str
    label: bool

def load_labelled_pairs(kind: KindOfPair = ANSWER_PAIRS) -> tuple[LabelledPair, ...]
def judge_as_the_system(judge: Judge) -> SystemUnderTest
def judge_agreement_eval(
    pairs: Sequence[LabelledPair], kind: KindOfPair = ANSWER_PAIRS
) -> Eval
```

`AnswerMatches` already has the shape of `Judge`, so the answer judge is passed as it is.
The reason of a failed score uses the kind's words: "judged right, labelled wrong".

- [ ] Change the existing tests to the new names (`pair.first`, `pair.second`,
      `pair.label`), with no change to any number they assert. Add
      `test_the_reason_of_a_miss_uses_the_words_of_the_kind_of_pair`: with a kind whose
      words are `("supported", "not supported")`, a missed pair labelled true has the
      reason `"judged not supported, labelled supported"`.
- [ ] Make the change, and update the two call sites.
- [ ] `npm run check`, then commit.

#### Task 2: the labelled passage pairs and the support judge

Files: create `example/labelled_passage_pairs.json`, `example/sentence_is_supported.py`,
`tests/test_sentence_is_supported.py`; modify `example/judge_agreement_eval.py`.

Interfaces this task produces:

```python
# example/judge_agreement_eval.py
PASSAGE_PAIRS = KindOfPair(
    "support judge agreement with a person",
    Path(__file__).with_name("labelled_passage_pairs.json"),
    ("passage", "sentence", "supported"),
    ("supported", "not supported"),
)

# example/sentence_is_supported.py
# It is given the text of the cited passages and a sentence without its markers.
SentenceIsSupported = Callable[[str, str], bool]

def sentence_is_supported(entailment_score: EntailmentScore) -> SentenceIsSupported
def keeping_its_results(entailment_score: EntailmentScore) -> EntailmentScore
```

`sentence_is_supported` gives true when `entailment_score(passages, sentence)` is at or
above `ENTAILMENT_THRESHOLD` of `example/answer_is_entailed.py`. `keeping_its_results`
calls the function it wraps once for each premise and hypothesis, and gives the kept
result after that.

The file holds twelve pairs, six of each label, each with `id`, `passage`, `sentence`
and `supported`. The passages are two to four sentences long. The six not supported
hold: a wrong figure, a claim the passage does not make, a claim the passage denies, a
condition left out, a claim true of another thing the passage names, and a claim that
goes further than the passage.

Tests, in `tests/test_sentence_is_supported.py`:

- [ ] `test_the_file_holds_six_passage_pairs_of_each_label`: twelve distinct ids, six
      labelled true.
- [ ] `test_a_sentence_is_supported_at_the_threshold_and_not_below_it`: a stand-in
      score of `ENTAILMENT_THRESHOLD` gives true, and the next float below gives false.
- [ ] `test_the_passages_are_the_premise_and_the_sentence_the_hypothesis`: the stand-in
      records its arguments, and they are `(passages, sentence)` in that order.
- [ ] `test_a_kept_result_is_not_asked_for_again`: the wrapped stand-in counts its
      calls. Two calls with the same texts count once, and a call with the texts
      swapped counts again.
- [ ] `test_the_read_of_the_support_judge_gives_the_rates_and_the_kappa`: a stand-in
      judge wrong on one pair of each label gives both rates as 5/6 and the kappa as
      2/3, over `judge_agreement_eval(load_labelled_pairs(PASSAGE_PAIRS), PASSAGE_PAIRS)`.
- [ ] Write the file and the code, `npm run check`, commit.

Then the pull request of step 1: a `CHANGELOG.md` line under Unreleased for the names
that changed in `example/judge_agreement_eval.py`, and this file's Status and checklist.

### Step 2, branch `score-citation-support`

#### Task 3: the recorded outputs and the system that replays them

Files: create `example/recorded_rag_outputs.json`,
`example/recorded_rag_application.py`, `tests/test_recorded_rag_application.py`.

```python
@dataclass(frozen=True)
class RagRecord:
    id: str
    question: str
    recorded_output: object

def load_rag_records(records_file: Path = RECORDS_FILE) -> tuple[RagRecord, ...]
def cases_of_records(records: Sequence[RagRecord]) -> tuple[Case, ...]  # expected is None
def replay_recorded_rag_outputs(records: Sequence[RagRecord]) -> SystemUnderTest
def application_answered(recorded_output: object) -> bool
```

A recorded output is `{"answer": text, "passages": [{"number": 1, "text": ...}],
"finished": true}`. `application_answered` is true when the output is a dict, `finished`
is true and it holds `answer`.

The eleven records, and what task 5's read makes of each:

| Record id | What it holds | Sentences | Cited | Supported | State of the response |
|---|---|---|---|---|---|
| `every-sentence-supported` | Two sentences, each with its passage | 2 | 2 | 2 | Succeeded |
| `one-sentence-supported` | One sentence with its passage | 1 | 1 | 1 | Succeeded |
| `one-of-three-not-supported` | The third sentence gives a figure its passage does not | 3 | 3 | 2 | Succeeded |
| `marker-on-the-wrong-passage` | The second sentence is true of passage 2 and marked `[1]` | 2 | 2 | 1 | Succeeded |
| `two-passages-for-one-sentence` | The first sentence is marked `[1][2]` and needs both | 2 | 2 | 2 | Succeeded |
| `sentence-with-no-marker` | The second of three sentences has no marker | 3 | 2 | 2 | Succeeded |
| `no-sentence-cited` | Two sentences and no marker | 2 | 0 | 0 | Succeeded |
| `marker-after-the-full-stop` | Each marker follows its sentence's full stop | 2 | 2 | 2 | Succeeded |
| `cited-sentence-not-supported` | One cited sentence its passage denies, and one with no marker | 2 | 1 | 0 | Succeeded |
| `marker-with-no-passage` | A marker `[4]` and three passages | | | | Malformed |
| `application-did-not-finish` | `finished` is false and there is no answer | | | | Not reached |

- [ ] `test_the_file_holds_the_eleven_records`: eleven distinct ids, those of the table.
- [ ] `test_a_record_is_replayed_for_its_case`: the system returns each record's output
      for the case of its id, and each case's input is the record's question.
- [ ] `test_the_application_answered_only_when_it_finished_with_an_answer`: true for a
      finished output with an answer; false for `finished` false, for no `answer`, and
      for an output that is not a dict.
- [ ] Write the file and the code, `npm run check`, commit.

#### Task 4: the splitter

Files: create `example/split_cited_sentences.py`, `tests/test_split_cited_sentences.py`.

```python
# One sentence as a JSON value: {"text": text without markers, "markers": [1, 2]}
SplitIntoSentences = Callable[[str], list[dict[str, object]]]

def split_at_sentence_ends(answer: str) -> list[dict[str, object]]
```

A sentence ends at `.`, `!` or `?` when markers, white space or the end of the text
follow it. Markers that follow the end, before the next sentence's first word, belong to
the sentence that ended. `markers` holds each number once, in rising order. `text` has
no marker and no white space at its ends. A comment at the function says what it covers:
a full stop inside a number is not an end, and a short form followed by a space, such as
"e.g. ", is taken as an end.

- [ ] `test_a_marker_before_the_full_stop_belongs_to_its_sentence`:
      `"Loans last 21 days [1]. Renewals add 7 days [2]."` gives two sentences with
      markers `[1]` and `[2]` and the texts without them.
- [ ] `test_a_marker_after_the_full_stop_belongs_to_the_sentence_that_ended`:
      `"Loans last 21 days. [1] Renewals add 7 days. [2]"` gives the same result.
- [ ] `test_a_sentence_with_two_markers_holds_both_in_rising_order`:
      `"A card is free [2][1]."` gives markers `[1, 2]`.
- [ ] `test_a_sentence_with_no_marker_has_none`.
- [ ] The four rows of "Inputs the tests must also cover" marked task 4, one test each.
- [ ] Write the code, `npm run check`, commit.

#### Task 5: the eval

Files: create `example/citation_support_eval.py`, `tests/test_citation_support_eval.py`.

```python
ANSWER_WITH_PASSAGES = "answer_with_passages"

def read_cited_answer(split: SplitIntoSentences) -> Callable[[object], Finding]
def all_or_nothing(scorer: Scorer) -> Scorer
def citation_support_eval(
    records: Sequence[RagRecord],
    is_supported: SentenceIsSupported,
    split: SplitIntoSentences = split_at_sentence_ends,
) -> Eval
```

The reader gives `Here({"sentences": [...], "passages": {"1": text, ...}})`. It gives
`NotHere()` when the output is not a dict or holds no `answer`, and `WrongShape` with a
reason when the answer is not text or is empty, when the passages are not a list of a
whole number with a text, when a number repeats, and when a marker's number is not among
the passages.

The eval is named "citation support", has one run, the one response, and
`process_completed=application_answered`. Its three metrics are those of the spec's
table, in that order and with those names, floors and bar. Each plans
`one_observation_per_case_per_run([ANSWER_WITH_PASSAGES])`. The premise of a sentence is
the texts of its passages in rising order of number, joined by one space. The first
metric's reason, when a sentence is not supported, is `"not supported: "` and the
sentences in double quotes, joined by a space. `all_or_nothing` gives 1.0 when the
scorer's number is 1.0 and 0.0 when it is not, with the scorer's reason.

The stand-in of the tests knows the three sentences a person judges not supported, and
judges the first sentence of `two-passages-for-one-sentence` supported only when the
premise holds the text of both passages.

The numbers of the read, worked out by hand from the table of task 3:

| Metric | Planned | Complete | Number |
|---|---|---|---|
| Cited sentences that are supported | 11 | 9 | 37/54 |
| Answers with every cited sentence supported | 11 | 9 | 5/9 |
| Sentences that carry a citation | 11 | 9 | 43/54 |

- [ ] `test_the_read_gives_the_three_numbers_worked_out_by_hand`: the names, the planned
      and Complete counts and the numbers of the table above, each Evaluable.
- [ ] `test_each_answer_has_the_score_worked_out_by_hand`: the first metric's score of
      each Complete record is Supported over Cited of task 3's table, and 0 for
      `no-sentence-cited` with the reason `"no sentence carries a citation"`.
- [ ] `test_a_sentence_with_two_passages_is_judged_against_both`: with a stand-in that
      ignores the second passage, `two-passages-for-one-sentence` scores 1/2.
- [ ] `test_the_reason_names_the_sentences_that_are_not_supported`.
- [ ] `test_a_marker_with_no_passage_is_malformed_and_an_unfinished_record_not_reached`.
- [ ] `test_all_or_nothing_keeps_the_reason_and_gives_one_only_for_a_full_score`.
- [ ] The row of "Inputs the tests must also cover" marked task 5.
- [ ] `test_the_read_is_saved_and_read_back_unchanged`.
- [ ] `test_the_gate_fails_on_the_first_metric_alone`: the one reason is
      `"cited sentences that are supported: below the target of 0.8"`.
- [ ] Write the code, `npm run check`, commit.

#### Task 6: the command and the documents

Files: `example/__main__.py`, `tests/test_example_reads.py`, `README.md`, `docs/SPEC.md`,
`docs/spec/harness.md`, `docs/DECISIONS.md`, `CHANGELOG.md`; delete this file.

```python
def main(
    answer_matches: AnswerMatches | None = None,
    is_supported: SentenceIsSupported | None = None,
) -> None
```

The model is loaded once when either is not given, and wrapped in `keeping_its_results`.
The reads run in this order: tool call accuracy, end result correctness, judge agreement
with a person, citation support, support judge agreement with a person. The two reads
of a judge use `SETTINGS_OF_THE_JUDGE`.

- [ ] Change `test_the_entry_module_prints_the_gate_and_ends_with_exit_code_1` to pass a
      stand-in for both judges and to expect the gate's reasons of all five reads.
- [ ] Change `main`, `npm run check`, commit.
- [ ] Run `uv run --group entailment python -m example` once with the real model, and
      take the numbers the documents quote from that run. If the support judge misses a
      bar on the passage pairs, stop and report it before changing a pair or the
      threshold.
- [ ] Documents: the README's example section and its "What it does" entry;
      `docs/SPEC.md` where it lists what is built and not built (scoring an application
      that declines to answer is not built); `docs/spec/harness.md`, "The example", with
      the tables of the new eval, the records and the rules 27, 28 and 38 that name the
      reads; one entry in `docs/DECISIONS.md` for the share per answer, the sentence
      with no marker and the model called in the scorer; `CHANGELOG.md`. Read the
      documents against each other and the code before the pull request.
- [ ] Delete this file, as `docs/work/README.md` says.

## Open questions

None.

## Notes for the next session

Step 1 is built on the branch `check-the-judge-on-passage-pairs`. Step 2 comes next, on
a branch of its own after step 1 merges.
