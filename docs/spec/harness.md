# The harness in detail

What `docs/SPEC.md` leaves out: the modules, the types, the swap points, the functions,
how a read proceeds, the example and the rules the tests check. The measurement rules
themselves are in `docs/spec/measurement-rules.md`, and this file uses their terms.

## Modules

The package is `eval_harness/`, on the standard library only. The example is a separate
package, `example/`, which the harness never imports. One module of the example uses an
entailment model, whose packages are in an optional dependency group.

Another project can install `eval_harness` from a version's git tag. The build section
of `pyproject.toml` names it as the one package of the install, so the example stays
in the repo. `eval_harness/py.typed` marks the package as typed for the installing
project's type checker.

| Module | What it holds |
|---|---|
| `eval_harness/measurement_states.py` | The three sets of states, `Response`, `Observation`, and which states are failures and which are present |
| `eval_harness/eval_definition.py` | Everything an eval's author supplies: `Case`, `ResponseSpec`, what a reader reports, `Metric`, `Bar` and `Eval` |
| `eval_harness/swap_points.py` | The types of the swap points, and `ReadSettings` |
| `eval_harness/plan_read.py` | The check of an eval, and the planned observations |
| `eval_harness/call_with_time_out.py` | One call to the system under test, under the time-out, and the four things a call can give back |
| `eval_harness/read_responses.py` | From what one call gave back to the case's status and the state of every response of that case and run |
| `eval_harness/collect_responses.py` | The loop over runs and cases, the retries and the stop |
| `eval_harness/assemble_observations.py` | Assembly |
| `eval_harness/report_metric.py` | Completeness, the outcome, the number, the comparison and the counts |
| `eval_harness/interval_of_scores.py` | The standard error and the 95% interval of a mean of scores, with cases as the unit, and the number of cases needed for a margin |
| `eval_harness/run_read.py` | The one entry point |
| `eval_harness/render_read_report.py` | A read report as text |
| `eval_harness/save_read_report.py` | A read report as JSON text, and the read report that such text holds |
| `eval_harness/gate_read.py` | A read, or a comparison of two reads, turned into pass or fail for a CI job |
| `eval_harness/compare_reads.py` | Two reads of one eval compared: for each metric, the observations whose score changed, and McNemar's test on them |
| `example/recorded_agent_outputs.json` | Eight made-up tasks for an agent, each with the tool calls and the answer expected of it and the output recorded for it |
| `example/recorded_agent.py` | The tasks, their cases, and the system under test, which returns the output recorded for a case |
| `example/tool_call_accuracy_eval.py` | The eval of the agent's tool calls, with a metric over all the tasks and one for each tool |
| `example/end_result_correctness_eval.py` | The eval of the agent's final answers |
| `example/answer_is_entailed.py` | The check of an answer with an entailment model |
| `example/labelled_answer_pairs.json` | Twelve made-up pairs of an expected answer and a given answer, each labelled right or wrong by hand |
| `example/labelled_passage_pairs.json` | Twelve made-up pairs of a passage and a sentence, each labelled supported or not by hand |
| `example/sentence_is_supported.py` | The check of a sentence against the passages it cites, with the same entailment model, and a wrapper that keeps the model's score for each pair of texts |
| `example/judge_agreement_eval.py` | The eval of a judge against the labels of either file: its true positive rate, its true negative rate and Cohen's kappa |
| `example/recorded_rag_outputs.json` | Eleven made-up questions on a city library's rules, each with the answer and the numbered passages an application returned for it |
| `example/recorded_rag_application.py` | The records, their cases, and the system under test, which returns the output recorded for a case |
| `example/split_cited_sentences.py` | An answer's text split into sentences, each with the citation markers it carries |
| `example/citation_support_eval.py` | The eval of an application's citations, with three metrics over one observation per answer |
| `example/task_success_eval.py` | The eval of whole tasks, whose one metric gathers a task's tool calls and its final answer into one observation |
| `example/__main__.py` | `uv run --group entailment python -m example` runs one read of each of the six evals, prints their reports, and ends with exit code 1 when a metric misses its bar |

## Types

Every record is a frozen dataclass. Runs are numbered from 1.

```python
class ResponseState(Enum):
    SUCCEEDED = "Succeeded"
    SKIPPED = "Skipped"
    ERRORED = "Errored"
    MALFORMED = "Malformed"
    NOT_RETURNED = "Not returned"
    NOT_REACHED = "Not reached"


class ObservationState(Enum):
    COMPLETE = "Complete"
    DEGRADED = "Degraded"
    ABSENT = "Absent"


class Outcome(Enum):
    INELIGIBLE = "Ineligible"
    NOT_QUALIFIED = "Not qualified"
    EVALUABLE = "Evaluable"


class ResponseAddress:
    run: int
    case_id: str
    name: str


class Response:
    address: ResponseAddress
    state: ResponseState
    value: object = None  # set only when Succeeded
    kind: str | None = None  # a finer kind under the state


class CaseStatus(Enum):
    NOT_STARTED = "Not started"
    STARTED_NOT_COMPLETED = "Started, not completed"
    COMPLETED = "Completed"


class Observation:
    id: str
    state: ObservationState
    responses: Mapping[ResponseAddress, Response]
    failure_states: frozenset[ResponseState]  # not empty only when Degraded
    expected: Mapping[str, object]  # by case id, for the cases it gathers
```

## What an eval's author supplies

```python
class Case:
    id: str
    input: object
    expected: object = None  # never given to the system under test


# What a reader reports about one response.
class Here:
    value: object


class WrongShape:
    kind: str | None = None


class ReportedError:
    kind: str | None = None


class LeftOutByTheSystem:  # the system chose not to run the step
    pass


class DidNotComeBack:  # it was started, and what came back shows that
    kind: str | None = None


class NotHere:  # the harness decides from the case's two events
    pass


Finding = (
    Here | WrongShape | ReportedError | LeftOutByTheSystem | DidNotComeBack | NotHere
)
Reader = Callable[[object], Finding]  # it is given what the call returned


class ResponseSpec:
    name: str
    read: Reader


class PlannedObservation:
    id: str
    gathers: frozenset[ResponseAddress]


PlanObservations = Callable[[Sequence[Case], int], Sequence[PlannedObservation]]


class Estimate:
    number: float
    lower_bound: float | None = None


Calculate = Callable[[Sequence[Observation]], Estimate]  # Complete observations only


class Score:
    number: float
    reason: str | None = None


# One Complete observation, and its score alone or with the reason for it
Scorer = Callable[[Observation], Score | float]


class Criterion:
    description: str
    is_met: Callable[[Sequence[Observation]], bool]  # Complete observations only


class Compared(Enum):
    NUMBER = "the number"
    LOWER_BOUND = "the lower bound of its interval"


class Direction(Enum):
    AT_OR_ABOVE = "at or above"
    AT_OR_BELOW = "at or below"


class Bar:
    target: float
    compared: Compared
    direction: Direction
    words_when_met: str
    words_when_not_met: str
    criteria: tuple[Criterion, ...] = ()


class Metric:  # its fields are given by keyword only
    name: str
    plan_observations: PlanObservations
    completeness_floor: float  # from 0.0 to 1.0
    scorer: Scorer | None = None  # a metric has a scorer or a calculation
    calculate: Calculate | None = None
    bar: Bar | None = None


ProcessCompleted = Callable[[object], bool]  # it is given what the call returned


class Eval:
    name: str
    cases: tuple[Case, ...]
    runs: int
    responses: tuple[ResponseSpec, ...]
    process_completed: ProcessCompleted
    metrics: tuple[Metric, ...]
```

The fields of `Eval` are what an author supplies. They are not swap points. None of them
can change a state, completeness, an outcome or a count: an author's function is given
data and returns data, and the harness decides the rest.

Three helpers for authors are built:

```python
def one_observation_per_case_per_run(
    response_names: Sequence[str],
) -> PlanObservations: ...
def one_observation_per_case(response_names: Sequence[str]) -> PlanObservations: ...
def at_least_complete_observations(count: int) -> Criterion: ...
```

## Swap points

```python
SystemUnderTest = Callable[[Case], object]
StopCheck = Callable[[], bool]


class ReadSettings:
    time_out_seconds: float
    retries: int
```

| Swap point | What is built | What a replacement must hold |
|---|---|---|
| `SystemUnderTest` | `replay_recorded_outputs`, in the example | It takes one case, with its `expected` taken off, and returns whatever the eval's readers can read. It may raise, and it may take longer than the time-out |
| `StopCheck` | `never_stop` | It returns true once the read is to stop. The harness does not ask it again after that |
| The output | `render_read_report` | It takes a `ReadReport` and changes nothing in it |
| The cases | `cases_of`, from the tasks in the example's file, with what each eval expects of a task | Each case has an id that no other case has |
| `AnswerMatches`, in the example | `answer_is_entailed`, with the entailment model | It takes the expected answer and the agent's answer, and returns whether the agent's answer is right |
| `SentenceIsSupported`, in the example | `sentence_is_supported`, with the entailment model | It takes the text of the passages a sentence cites and the sentence without its markers, and returns whether the passages support the sentence |
| `SplitIntoSentences`, in the example | `split_at_sentence_ends` | It takes an answer's text and returns its sentences in order, each with its text without markers and the numbers of its markers, each once and rising |

A replacement is passed to `run_read` or built before it. No module of the harness
changes. `AnswerMatches` belongs to the example's second eval and not to the harness:
how an answer is judged is particular to an eval.

## Functions

```python
class EvalDefinitionError(ValueError): ...


class ReadPlan:
    evaluation: Eval
    settings: ReadSettings
    planned_observations: Mapping[str, tuple[PlannedObservation, ...]]  # by metric name


def plan_read(evaluation: Eval, settings: ReadSettings) -> ReadPlan: ...


# What one call gave back.
class Returned:
    value: object


class Raised:
    message: str  # the error's type and its text


class TimedOut:
    pass


class NotSent:
    pass


CallResult = Returned | Raised | TimedOut | NotSent


def call_with_time_out(
    system: SystemUnderTest, case: Case, time_out_seconds: float
) -> CallResult: ...


def read_responses(
    specs: Sequence[ResponseSpec],
    run: int,
    case: Case,
    call_result: CallResult,
    case_status: CaseStatus,
) -> tuple[Response, ...]: ...


def case_status(
    call_result: CallResult, process_completed: ProcessCompleted
) -> CaseStatus: ...


def never_stop() -> bool: ...


class Collected:
    responses: Mapping[ResponseAddress, Response]
    case_statuses: Mapping[tuple[int, str], CaseStatus]  # by run and case id


def collect_responses(
    plan: ReadPlan, system: SystemUnderTest, should_stop: StopCheck
) -> Collected: ...


def observation_state(states: Iterable[ResponseState]) -> ObservationState: ...


def assemble_observations(
    planned: Sequence[PlannedObservation],
    responses: Mapping[ResponseAddress, Response],
    expected: Mapping[str, object],  # what each case expects, by case id
) -> tuple[Observation, ...]: ...


class CountAndShare:
    count: int
    share: float  # of the planned observations


class MetricReport:
    metric_name: str
    outcome: Outcome
    number: float | None  # only when Evaluable
    lower_bound: float | None  # only when Evaluable; rule 31, or the calculation's
    against_target: str | None  # the bar's words; only when Evaluable with a bar
    has_bar: bool
    bar_met: bool | None  # only when Evaluable with a bar
    scores: Mapping[str, float]  # by observation id; only when Evaluable with a scorer
    score_reasons: Mapping[str, str]  # by observation id; where the scorer gave one
    cases_of_scores: Mapping[str, tuple[str, ...]]  # by observation id; its case ids
    completeness: float
    completeness_floor: float
    planned_count: int
    complete_count: int
    complete_with_none_succeeded_count: int  # Complete, and every response Skipped
    degraded: CountAndShare
    absent: CountAndShare
    response_failures: Mapping[ResponseState, int]  # the four failure states
    response_failure_kinds: Mapping[tuple[ResponseState, str], int]


def report_metric(
    metric: Metric, observations: Sequence[Observation]
) -> MetricReport: ...


def standard_error_of_the_mean(
    scores_of_each_case: Sequence[Sequence[float]],
) -> float: ...


def lower_bound_at_95_percent(number: float, standard_error: float) -> float: ...


def cases_needed_for_margin(margin: float, standard_deviation: float = 0.5) -> int: ...


class ReadReport:
    eval_name: str
    responses: Mapping[ResponseAddress, Response]
    case_statuses: Mapping[tuple[int, str], CaseStatus]
    case_status_counts: Mapping[CaseStatus, int]
    metric_reports: tuple[MetricReport, ...]


def run_read(
    evaluation: Eval,
    system: SystemUnderTest,
    settings: ReadSettings,
    should_stop: StopCheck = never_stop,
) -> ReadReport: ...


def count_case_statuses(
    case_statuses: Mapping[tuple[int, str], CaseStatus],
) -> Mapping[CaseStatus, int]: ...


def render_read_report(report: ReadReport) -> str: ...


def read_report_to_json(report: ReadReport) -> str: ...


def read_report_from_json(text: str) -> ReadReport: ...


class MetricComparison:
    metric_name: str
    paired_count: int  # the observations with a score in both reads
    mean_difference: float | None  # the candidate's score less the baseline's
    fail_to_pass: tuple[str, ...]  # observation ids; a score of 0, then of 1
    pass_to_fail: tuple[str, ...]
    p_value: float | None  # of McNemar's exact test; none when it does not apply
    only_in_baseline: tuple[str, ...]  # observation ids with a score in one read
    only_in_candidate: tuple[str, ...]


class ReadComparison:
    eval_name: str
    metrics: tuple[MetricComparison, ...]


def compare_reads(baseline: ReadReport, candidate: ReadReport) -> ReadComparison: ...


def p_value_of_changes(fail_to_pass: int, pass_to_fail: int) -> float: ...


class GateResult:
    passed: bool
    reasons: tuple[str, ...]  # empty when passed


def gate_read(report: ReadReport) -> GateResult: ...


def gate_comparison(comparison: ReadComparison, level: float = 0.05) -> GateResult: ...
```

## How a read proceeds

1. `plan_read` checks the eval and the settings, and calls each metric's
   `plan_observations` once with the cases and the number of runs.
2. `collect_responses` goes through the runs, and in each run through the cases, in the
   order the eval gives them.
3. Before each case it asks `should_stop`. Once the answer is true, no further call is
   made and `should_stop` is not asked again. Every case not yet sent, in this run and
   in later runs, is read as `NotSent`.
4. Otherwise `call_with_time_out` runs the system on a daemon thread and waits up to
   the time-out. It gives back `Returned`, `Raised` or `TimedOut`. A call that passed
   its time-out is left to run on, and its late answer is discarded.
5. `case_status` gives the case its status for this run: Not started for `NotSent`,
   Completed for `Returned` when the eval's `process_completed` says so, and Started,
   not completed otherwise. `read_responses` turns the call's result into one response
   per name. For `Returned` it calls each reader, whatever the value returned, and a
   reader's `NotHere` becomes Skipped for a Completed case and Not reached otherwise. For the other results nothing can
   be read, and every response of the call gets the same state: Not reached for
   `NotSent`, Errored for `Raised` and Not returned for `TimedOut`.
6. A response is given its state on its own. No response's state depends on another
   response's state.
7. When any response of the call is a failure and retries are left, it asks
   `should_stop` again. If the read has not stopped, the call is sent again from step
   4. The last attempt's responses and case status are kept.
8. After the last case of the last run, `assemble_observations` builds each metric's
   observations, each with what its cases expect, and `report_metric` reports each
   metric. For an Evaluable metric it
   calls the metric's scorer once for each Complete observation and takes the mean of
   the scores as the number, or it calls the metric's calculation once.

## The example

The example evaluates an agent that answers a question by calling tools. It does not
run an agent. `example/recorded_agent_outputs.json` holds eight tasks, and for each one
the output an agent returned for it: the tool calls it made, its final answer, and
whether it finished. The tasks and the outputs are made up and written by hand, so that
the read shows several states. `replay_recorded_outputs` is the system under test: it
takes a case and returns the output recorded for that task. Each of the three evals of
the agent builds its own cases from the tasks with `cases_of`: a case's `expected` is
the task's expected tool calls in one eval, its expected answer in another, and both
in the eval of whole tasks. A live agent takes its place as a function that returns
its output in the same shape.

The first two evals on the tasks have one response each and one run.
`uv run --group entailment python -m example` runs one read of each of the three, so a
live agent is called three times per task. The table gives
the one metric of the second eval, and the metric over all the tasks of the first.

| | Tool call accuracy | End result correctness |
|---|---|---|
| Response | `tool_calls` | `final_answer` |
| Reader | A list of calls, each a tool's name with parameters, is here, and so for an empty list. A call in another shape is the wrong shape. A call that holds an error is a reported error | Text is here. No answer is not here. Anything else, an empty text included, is the wrong shape |
| Planned observations | One per task, gathering `tool_calls` | One per task, gathering `final_answer` |
| Scorer | 1 when the calls are the expected ones, the same tools in the same order with the same parameters, and 0 when they are not. Skipped tool calls count as no call, which is a match when the task expects none | 1 when the answer is right and 0 when it is not. A Skipped answer is right when the task expects no answer |
| Number | The mean of the scores: the share of Complete observations whose calls match | The mean of the scores: the share of Complete observations whose answer is right |
| Floor | 0.7 | 0.8 |
| Bar | At or above 0.8, on the number, with at least 5 Complete observations | At or above 0.8, on the number, with at least 5 Complete observations |

The tool call eval has one more metric for each tool that a task expects, named
"calls to" the tool "that match". It plans one observation for each task that expects
the tool, gathering `tool_calls`. Its number is the share of those Complete
observations in which the agent's calls to the tool are the expected calls to it, in
the same order with the same parameters. Calls to other tools are left out on both
sides of that comparison. They still count for the observation's state: the reader
reads the whole list, so an error from another tool in the same task makes the
observation Degraded for this tool too. A call to the tool in a task that does not expect it is outside the tool's
metric, and the metric over all the tasks counts it. The floor is 0.5 and there is no
bar, because one to three tasks expect each tool.

| Tool | Tasks that expect it | Complete | Number |
|---|---|---|---|
| `get_weather` | 3 | 2 | 1.000 |
| `find_calendar_event` | 2 | 1 | 1.000 |
| `find_train_fare` | 1 | 1 | 1.000 |
| `convert_currency` | 2 | 2 | 0.500 |

Both evals use the same check that the process completed: the output says the agent
finished.

An answer is right when `AnswerMatches` says so. The built one, `answer_is_entailed`,
asks an entailment model whether the agent's answer entails the expected answer, and
takes a probability of 0.5 or more as yes. It is one direction only, so an answer that
says more than the expected one is still right. The model is
`MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` at a pinned revision, on the CPU.
`load_entailment_model` loads it, and the first use downloads its weights. The tests do
not load it: the example's test read uses a stand-in written in the test.

A third eval, `judge_agreement_eval`, evaluates `AnswerMatches` itself. Its system
under test is the judge, through `judge_as_the_system`. Each case is one of the twelve
pairs in `example/labelled_answer_pairs.json`: its input is the two answers, and its
`expected` is the label a person gave, true for right. The judge is given the answers
and never the label. The one response is `verdict`, which is here when it is true or
false. The process has completed when a verdict came back, so a verdict that is not
there is Not reached. The pairs are made up, six of each label.

| Metric | Planned observations | Number | Floor | Bar |
|---|---|---|---|---|
| True positive rate | One per pair labelled right | From a scorer: the share the judge says are right | 0.8 | At or above 0.8 |
| True negative rate | One per pair labelled wrong | From a scorer: the share the judge says are wrong | 0.8 | At or above 0.8 |
| Cohen's kappa | One per pair | From a calculation, `cohens_kappa`: the observed agreement less the agreement by chance, over one less the agreement by chance | 0.8 | At or above 0.6, with Complete pairs of both labels |

What the eight recorded outputs hold, and what each eval makes of them:

| Task | The recorded output | `tool_calls` | `final_answer` |
|---|---|---|---|
| `weather-in-lisbon` | The expected call, and a right answer | Succeeded, matches | Succeeded, right |
| `weather-on-the-day-of-the-team-lunch` | The two expected calls, and a right answer | Succeeded, matches | Succeeded, right |
| `train-fare-in-dollars` | A wrong parameter in the second call, and a wrong answer | Succeeded, does not match | Succeeded, wrong |
| `two-hundred-euros-in-pounds` | A call that was not needed before the expected one, and a right answer | Succeeded, does not match | Succeeded, right |
| `days-in-two-weeks` | No call, as expected, and a right answer | Succeeded, matches | Succeeded, right |
| `book-a-flight-to-madrid` | No call and no answer, as expected: the agent has no tool for it, and it finished | Succeeded, matches | Skipped, right |
| `weather-in-berlin-tomorrow` | The tool reported an error, and the agent did not finish | Errored | Not reached |
| `date-of-the-dentist-appointment` | A call whose parameters are not an object, and a right answer | Malformed | Succeeded, right |

For the Madrid task and the Berlin task the `final_answer` reader reports the same
thing, that the answer is not here. The harness makes it Skipped for the Madrid task,
because that case completed, and Not reached for the Berlin task, because it did not.

### The eval of citation support

A fourth eval, `citation_support_eval`, is for an application that answers a question
from retrieved passages and cites them. `example/recorded_rag_outputs.json` holds
eleven records, made up and written by hand. A recorded output holds `answer`, the text
with markers such as `[1]`; `passages`, each with its `number` and `text`; and
`finished`. `replay_recorded_rag_outputs` is the system under test, and a case expects
nothing: an answer is checked against its own passages. The process has completed when
the output says the application finished and holds an answer, so an answer that is not
there is Not reached.

The one response is `answer_with_passages`. Its reader splits the answer into sentences
with `SplitIntoSentences`, a swap point of the example, and gives the sentences, each
with its text and its markers, and the passages by number. The built splitter,
`split_at_sentence_ends`, ends a sentence at a full stop, "!" or "?" that is followed,
after any markers, by white space or the end of the text. Those markers belong to the
sentence that ended. A full stop inside a number is not an end, and a short form with a space after
it, such as "e.g. ", is taken as one. The response is the wrong shape when the answer
is not text, is empty or has no sentence, when the passages are not a list of a whole number with
a text or a number repeats, and when a marker's number is not among the passages.

A cited sentence is a sentence with one marker or more. It is supported when
`SentenceIsSupported` says so. The built one, `sentence_is_supported`, asks the
entailment model whether the texts of the cited passages, joined in the order of their
numbers, entail the sentence without its markers, at the same threshold as the check of
an answer. `keeping_its_results` wraps the model so that it is asked once for each
premise and hypothesis.

Each metric plans one observation per record, gathering `answer_with_passages`, with a
floor of 0.8.

| Metric | Score of one answer | Number | Bar |
|---|---|---|---|
| Cited sentences that are supported | The share of its cited sentences that are supported, and 0 for an answer with no cited sentence. The reason gives the sentences that are not supported | The mean of the scores | At or above 0.8, on the number, with at least 5 Complete observations |
| Answers with every cited sentence supported | 1 when the first metric's score is 1, and 0 when it is not, with the same reason. `all_or_nothing` builds it from the first metric's scorer | The share of answers | None |
| Sentences that carry a citation | The share of its sentences that are cited | The mean of the scores | None |

What the eleven records hold, and what the read makes of them with the judge written
in the test:

| Record | The recorded output | Sentences | Cited | Supported | `answer_with_passages` |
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

| Metric | Planned | Complete | Number |
|---|---|---|---|
| Cited sentences that are supported | 11 | 9 | 37/54 |
| Answers with every cited sentence supported | 11 | 9 | 5/9 |
| Sentences that carry a citation | 11 | 9 | 43/54 |

A fifth eval is `judge_agreement_eval` with `PASSAGE_PAIRS`: it evaluates
`SentenceIsSupported` on the twelve pairs of `example/labelled_passage_pairs.json`, six
of each label, with the same three metrics as the third eval.

### The eval of whole tasks

A sixth eval, `task_success_eval`, reads the agent's recorded outputs again. It names
both responses, `tool_calls` and `final_answer`, with the readers of the first two
evals, and a case's `expected` holds the task's expected tool calls and its expected
answer, each under the name of its response. Its one metric, "tasks with the expected
calls and a right answer", plans one observation per task that gathers both responses.
The scorer gives the lower of the two scores the first two evals give, with the
reasons of both, so a task is right only when its calls match and its answer is
right. The floor is 0.7 and there is no bar.

An observation is Complete only when every response it gathers Succeeded or was
Skipped. The table gives what that makes of the eight tasks: 6 are Complete, of which
4 are right, and 2 are Degraded.

| Task | `tool_calls` | `final_answer` | The observation of both |
|---|---|---|---|
| `weather-in-lisbon` | Succeeded, matches | Succeeded, right | Complete, 1 |
| `weather-on-the-day-of-the-team-lunch` | Succeeded, matches | Succeeded, right | Complete, 1 |
| `train-fare-in-dollars` | Succeeded, does not match | Succeeded, wrong | Complete, 0 |
| `two-hundred-euros-in-pounds` | Succeeded, does not match | Succeeded, right | Complete, 0 |
| `days-in-two-weeks` | Succeeded, matches | Succeeded, right | Complete, 1 |
| `book-a-flight-to-madrid` | Succeeded, matches | Skipped, right | Complete, 1 |
| `weather-in-berlin-tomorrow` | Errored | Not reached | Degraded, no score |
| `date-of-the-dentist-appointment` | Malformed | Succeeded, right | Degraded, no score |

The answer of `date-of-the-dentist-appointment` is right, and the eval of the answers
scores it. Here its call cannot be read, so the observation is Degraded and the task
has no score.

## Rules

Each rule is checked by one or more tests. The tests use small systems written inside
the test, and no test uses the network, a key or a clock that waits longer than a
fraction of a second.

The plan

1. `plan_read` raises `EvalDefinitionError`, before any call to the system, when any of
   these does not hold: the runs are 1 or more; there is at least one case, and no two
   cases share an id; there is at least one response, and no two share a name; the
   time-out is above 0 and no longer than a thread can wait, which rules out
   infinity, and the retries are 0 or more; no two metrics share a name, and
   each floor is from 0 to 1; each metric plans at least one observation, and no two of
   its observations share an id; each observation gathers at least one address, and
   every address names a run, a case and a response of the eval.
2. A metric's planned observations are the same whatever the system returns.
   `plan_observations` is called once, and is given only the cases and the number of
   runs.

Responses

3. After a read there is exactly one response for every run, case and response name,
   and one case status for every run and case.
4. A reader that reports `Here` gives Succeeded, with the value, and so for an empty
   list. `WrongShape` gives Malformed, `ReportedError` gives Errored, `LeftOutByTheSystem`
   gives Skipped and `DidNotComeBack` gives Not returned. `NotHere` gives Skipped when
   the case completed, and Not reached when it did not.
5. A response's state is the one its own reader's report gives, whatever the other
   responses of the call are. A case is Not started when it was never sent, Completed
   when its call returned and `process_completed` is true of what it returned, and
   Started, not completed otherwise: when `process_completed` is false, or the call
   raised or passed its time-out.
6. A call that raises gives Errored to every response of the call. That includes a
   time-out error the system raises itself.
7. A call that is still running when its time-out passes gives Not returned to every
   response of the call, with the kind `time-out`. The call's late answer changes
   nothing.
8. A call that returns gives its readers what it returned, whatever that is, an empty
   value included. The system is given each case with its `expected` set to none.
9. `should_stop` is asked before each case. Once it is true, the system is not called
   again, and every response of every case not yet sent is Not reached. A stop check
   that later returns false does not restart the read.
10. A case that was sent before the stop keeps the states its call gave.
11. A call with any failed response is sent again, at most `retries` times, and not
    after the first attempt with no failure. The responses kept are those of the last
    attempt, so a response that Succeeded on an earlier attempt can end as a failure.
    A call with no failed response is never sent again, and no call is sent
    again once `should_stop` is true.
12. A kind given by a reader stays on the response. A reader that returns something
    other than one of the six reports ends the read with an error.

Observations

13. `observation_state` gives Complete when every state is Succeeded or Skipped, and so
    for every state Skipped. It gives Degraded when at least one state is present and
    at least one is a failure. It gives Absent when none is present and at least one is
    Not returned or Not reached. One test checks every combination of states up to
    three responses, and that the order of the states does not change the result.
14. A Degraded observation's `failure_states` are the failure states among its
    responses. They are empty for Complete and Absent.
15. Assembly returns observations that hold the same responses `collect_responses`
    produced, unchanged. An observation's `expected` holds what each case it gathers
    a response of expects, by case id, and no other case.

Outcomes

16. Completeness is the Complete observations divided by the planned observations. The
    observations of cases never sent are in the planned ones.
17. The outcome is Ineligible when completeness is below the floor, and not when it
    equals the floor. It is also Ineligible when no observation is Complete, whatever
    the floor, a floor of 0 included.
18. With a bar, completeness at or above the floor and at least one Complete
    observation, the outcome is Not qualified
    when any criterion is not met by the Complete observations.
19. Otherwise the outcome is Evaluable. A metric with no bar is never Not qualified.
20. `calculate`, `scorer` and every criterion are given only Complete observations.
    Neither `calculate` nor `scorer` is called unless the outcome is Evaluable, and no
    criterion is called when the outcome is Ineligible.

The report

21. `number` is set exactly when the outcome is Evaluable.
22. `against_target` is set exactly when the outcome is Evaluable and the metric has a
    bar. It is the bar's `words_when_met` when the compared value stands to the target
    as the direction says, and `words_when_not_met` otherwise. Both directions are
    tested with the compared value equal to the target, which meets the bar.
    `has_bar` says whether the metric has a bar, and `bar_met` is true or false
    exactly when `against_target` is set, and none otherwise.
23. A bar that compares the lower bound, with a calculation that returns no lower
    bound, ends the read with an error. With a scorer, such a bar compares the lower
    bound of rule 31, and the outcome is Not qualified when rule 31 gives no lower
    bound: the Complete observations are of one unit, or two units share a case. The
    scorer is not called then.
24. `degraded` and `absent` hold the count, and the count divided by the planned
    observations. The Complete, Degraded and Absent counts add up to `planned_count`.
    `complete_with_none_succeeded_count` is the number of Complete observations in
    which no response Succeeded.
25. `response_failures` counts, for each of the four failure states, the distinct
    responses the metric's planned observations gather. A response gathered by two
    observations is counted once. `response_failure_kinds` counts the same responses by
    state and kind, for those that have a kind.

The whole

26. An error raised by a reader, `process_completed`, `plan_observations`, `scorer`,
    `calculate` or a criterion is not caught. The read ends with it.
27. No module of `eval_harness` imports `example`, and `pyproject.toml` lists no
    package the harness needs at run time. The packages of the example's entailment
    model are in a dependency group that only the example's own read installs.
28. The example's six reads, with a stand-in written in the test for the entailment
    model, run with no network and no key, and give the outcomes, the numbers and the
    counts written in the test.
29. `case_status_counts` holds, over all runs, the number of cases in each of the three
    statuses, and the three add up to the cases times the runs.

Scores

30. A metric with a scorer and a calculation, or with neither, is refused before any
    call. So is a metric with a scorer and a bar whose direction is `AT_OR_BELOW`: the
    higher score is the better outcome, and the comparison of two reads takes a
    score that went from 1 to 0 as worse. A calculation's bar can have either
    direction. For an Evaluable metric with a scorer, `scores` holds the score of each
    Complete observation by its id, and `number` is their mean. A scorer that returns
    true or false gives 1 or 0. A scorer that returns a `Score` with a reason has
    the reason kept in `score_reasons` by the same id, and the text report prints it
    after the score. `cases_of_scores` holds, by the same id, the ids of the cases
    the observation gathers, in order. `scores` and `cases_of_scores` are empty for
    a metric with a calculation, and for a metric that is not Evaluable.
31. For an Evaluable metric with a scorer and Complete observations of two or more
    units, `lower_bound` is the lower end of the 95% interval of the mean: `number`
    less 1.96 standard errors, by the normal approximation. The unit of the standard
    error is the case and not the score, because the scores of one case over several
    runs are not independent. The observations that gather responses of the same
    cases are one unit. Each unit gives the sum of its scores less its number of
    scores times `number`. The standard error is the square root of the sum of the
    squares of those differences, times the units over the units less one, divided by
    the number of scores. With the same number of scores in every unit, that is the
    standard deviation of the units' means over the square root of the number of
    units. `lower_bound` is none with Complete observations of one unit, and when two
    units share a case, because their scores are then not independent.
    `standard_error_of_the_mean` refuses fewer than two units and a unit with no
    score.
32. `cases_needed_for_margin` gives the number of cases, with one run, whose 95%
    interval reaches a wanted margin to each side: 1.96 times the standard deviation
    over the margin, squared and rounded up. The standard deviation is 0.5 unless
    given, the largest that scores of 1 and 0 can have. The number is never below
    two, the fewest cases that give an interval. A margin of 0 or less is refused.

Plans

33. `one_observation_per_case` plans one observation for each case, with the case's id
    as its id, which gathers the named responses of every run. A scorer is then given
    a case's responses over all the runs, and can grade whether the case passed in
    every run or in one of them. A response that failed in one run keeps the case's
    observation from being Complete, so the case has no score. By the assembly rules
    the observation is Degraded when one of its responses is present, and Absent
    when none is. Each case is one unit of the interval of rule 31.

A saved read

34. `read_report_to_json` gives a `ReadReport` as JSON text, and
    `read_report_from_json` gives the report held in such text, equal to the one that
    was saved. The text is one object: `format`, which is 1; `eval_name`; `responses`,
    a list with the run, the case id, the name, the state, the value and the kind of
    each response; `case_statuses`, a list with the run, the case id and the status
    of each case; and `metric_reports`, a list with every field of each
    `MetricReport`. A state, a status and an outcome are saved by their names in the
    measurement rules, such as "Not returned". `response_failure_kinds` is a list
    with the state, the kind and the count of each entry, because a JSON key is text.
    `case_status_counts` is not saved, and is counted again on reading. A response's
    value is saved as it is, so it must be a JSON value that reads back as it is:
    none, true or false, a finite number, text, a list of such values, or a dict of
    them with text keys, each of exactly that type. A tuple, a key that is not text,
    a number that is not finite, a member of an enum, a list or a dict that holds
    itself and any other object are refused with a `ValueError` that names the
    response. An eval's reader is the
    place to turn a value into a JSON value. A metric's number, lower bound and
    scores must be finite, and a report with one that is not is refused with a
    `ValueError`. Text whose `format` is not the number 1 is refused, true included.
    Text of format 1 that lacks a field, as text written before a field was added
    does, is refused with a `ValueError` that names the field.
    Writing the text to a file, and reading it from one, is the caller's.

A comparison of two reads

35. `compare_reads` takes a baseline read and a candidate read of the same eval and
    gives one `MetricComparison` for each metric, in the baseline's order. Reads
    whose eval names differ, or whose metrics do not have the same names, are
    refused with a `ValueError`. A pair is an observation with a score in both
    reads, found by its id. An observation with a score in one read only is listed
    in `only_in_baseline` or `only_in_candidate` and is not a pair. A pair whose
    observation gathers other cases in the second read is refused.
    `mean_difference` is the mean over the pairs of the candidate's score less the
    baseline's, and none with no pair. When every paired score is 0 or 1,
    `fail_to_pass` and `pass_to_fail` hold the ids of the pairs whose score changed
    each way. Otherwise both are empty.
36. `p_value` is the two-sided p-value of McNemar's exact test on the two counts of
    changed pairs: the probability, when a changed pair is as likely to have gone
    one way as the other, of a split at least as uneven. It is twice the sum of the
    binomial probabilities up to the smaller count, and 1 at most. It is 1 when no
    pair changed. It is none when a paired score is not 0 or 1, when there is no
    pair, and when two pairs share a case, because the test takes the pairs as
    independent. With `one_observation_per_case_per_run` and more than one run, the
    runs of one case share the case. `p_value_of_changes` gives the same number
    from the two counts, and refuses a count below 0.

A gate

37. `gate_read` gives a `GateResult` that has not passed when a metric with a bar has
    `bar_met` false, with the bar's words as the reason, or has an outcome that is
    not Evaluable, since it then has no number to compare. A metric with no bar
    cannot fail it. `gate_comparison` has not passed when a metric of the comparison
    has more pairs in `pass_to_fail` than in `fail_to_pass` and a `p_value` below
    the level, which is 0.05 unless given. A `p_value` equal to the level passes, and
    so does a metric whose `p_value` is none. A level that is not above 0 and below
    1 is refused. Each reason begins with the metric's name, and a reason of
    `gate_comparison` gives the p-value and the level in full, with no rounding.
    The example's entry module prints "Gate: pass" or "Gate: fail" with the reasons
    of its reads after the reports, and ends with exit code 1 on a fail.

The eval of the judge

38. `judge_agreement_eval` plans the true positive rate over the pairs labelled right
    and the true negative rate over the pairs labelled wrong, and a score of 0 has
    the reason "judged" one way, "labelled" the other. It takes a `KindOfPair`,
    which names the eval, the file of labelled pairs, the file's three keys and the
    two words of a label: `ANSWER_PAIRS`, with "right" and "wrong", or
    `PASSAGE_PAIRS`, with "supported" and "not supported". The judge is given the two
    texts of a pair in the order of the keys. `cohens_kappa` gives the
    share of Complete pairs whose verdict is the label, less the agreement by chance,
    over one less the agreement by chance. The agreement by chance is the product of
    the two shares of right, of the verdicts and of the labels, plus the product of
    the two shares of wrong. It is 1 for full agreement, 0 for chance and -1 for a
    judge that is always the other way on even labels. The kappa metric is Not
    qualified when its completeness is at or above the floor and the Complete pairs
    have one label only, since the agreement by chance can then be the whole. A
    verdict that is not true or false is Malformed, and one that is not there is Not
    reached. The kappa is worked out in whole numbers with one division, so a kappa
    equal to the target meets the bar.

The eval of citation support

39. `split_at_sentence_ends` ends a sentence at a full stop, "!" or "?" that is
    followed, after any markers, by white space or the end of the text, and not at a
    full stop inside a number.
    Markers before the end, and markers after it up to the next sentence's first
    word, belong to the sentence. A sentence's markers hold each number once, rising,
    and its text holds no marker. Text after the last end is a sentence, and an
    answer of white space or markers alone has none.
40. `citation_support_eval` scores an answer by the share of its cited sentences that
    `SentenceIsSupported` says are supported, given the texts of the cited passages
    joined by a space in the order of their numbers. An answer with no cited sentence
    scores 0 with the reason "no sentence carries a citation", and a score below 1
    has the reason "not supported:" and the sentences in double quotes. The second
    metric's score is 1 when the first's is 1 and 0 when it is not, with the same
    reason. The third metric's score is the share of the answer's sentences that
    have a marker. An output with no answer is not completed, so its response is Not
    reached. A marker whose number is not among the passages, an answer that is not
    text or has no sentence, and passages in another shape are Malformed.
41. `sentence_is_supported` says yes at the example's threshold and no below it, and
    gives the model the passages as the premise and the sentence as the hypothesis.
    `keeping_its_results` asks the model once for each premise and hypothesis.
42. An install of the project in another project holds `eval_harness` alone, with its
    `py.typed` marker. The example and the tests are not installed. A test reads the
    build settings, and the CI workflow builds the package and checks its files.
43. `task_success_eval` plans one observation per task that gathers `tool_calls` and
    `final_answer`. The observation is Complete only when both Succeeded or were
    Skipped, so a task with a response that failed has no score, whatever its other
    response holds. A Complete observation scores 1 only when the calls match and the
    answer is right, and a score of 0 carries the reason of each part that is not.
