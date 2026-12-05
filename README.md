# Evaluation harness template

A small evaluation harness to start from. It sends a fixed set of inputs to a system
under test, reads what came back, and computes metrics from it. For each metric it says
whether the data is good enough to give a number, and how the number stands against its
target.

Every evaluation written on it follows the same measurement rules: what state a response
ends in, when an observation counts, how completeness is worked out, and when a metric
gets a number. The harness holds the rules, and an evaluation supplies only what is
particular to it.

It is a template, not a finished product. It builds the least that makes a harness work,
puts each part that differs between uses behind a swap point, and lists what it leaves
out and where each would attach.

The system under test can be a model, a retrieval step, a pipeline of several steps or
any other program. Nothing in the project belongs to one kind of system or one domain.

## Status

The harness is built up to its one entry point: `run_read` takes an eval, a system
and the read's settings, and returns a report for each metric. The report as text and
the example are not built yet.
`docs/SPEC.md` describes what will be built, and `docs/work/build-the-harness.md` holds
the build steps. This README gains the commands that run the example when they exist.

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It needs Node.js and
[gitleaks](https://github.com/gitleaks/gitleaks) as well as uv. `AGENTS.md` says how to
work in the repo.

A repo made from this one inherits the review workflow. It needs the Actions secrets
`OPENROUTER_API_KEY` and `ANTHROPIC_API_KEY`, and each run is paid. Delete
`.github/workflows/review-pull-requests.yaml` in a repo that does not use it.

## How it works

The system under test runs its own process. The harness sends each input in, looks for
each response the evaluation names in what came back, and gives every response one of
six states. It then gathers the responses into the observations each metric planned
before the read, and reports each metric.

![One read: the steps of run_read, the system under test and the swap points](docs/images/architecture.svg)

Each step is described in `docs/SPEC.md`, and the rules in
`docs/spec/measurement-rules.md`.

## Swap points

A swap point is a part with one built implementation that someone starting from the
template is likely to replace.

| Swap point | What is built |
|---|---|
| The system under test | A made-up pipeline over whole numbers, with two steps |
| The stop check | One that never stops the read |
| The output | A read report as text |
| The seeds | A short list written in the example evaluation |

What the template leaves out, such as a stored baseline and calls in parallel, is listed
with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the harness works, what is built and what is not |
| `docs/spec/measurement-rules.md` | The terms, the states, completeness, the outcomes and what a read reports |
| `docs/spec/harness.md` | The modules, the types, the functions, the example and the rules the tests check |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/work/build-the-harness.md` | The build steps |
| `eval_harness/` | The package. `docs/spec/harness.md` lists its modules |
| `tests/` | The tests |
| `package.json`, `pyproject.toml`, `lefthook.yml`, `.gitleaks.toml` | The checks and the pre-commit hook |
| `.github/workflows/ci.yaml` | The `check` job, which runs `npm run check` on every push |
| `.github/workflows/review-pull-requests.yaml` | The review of each pull request by `ai-code-review`, which is paid |
| `.ai-code-review.toml` | The settings of that review: the lock file is left out of what it reads |
| `.claude/settings.json` | The hooks for Claude Code: the checks at the end of a turn, and no edits to `.env` |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |
