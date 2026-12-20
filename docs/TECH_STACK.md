# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen, for example the language and framework of the frontend and of the backend,
the database, and where the app is hosted. The dependency files list every package, so
this file lists only the choices a change should not go against. The test, lint and format
tools are in `docs/agents/CHECKS.md`.

Update it in the same change that adds or replaces a choice.

## Choices

- Python 3.12. The typing the code uses is in the standard library.
- The standard library only at run time, for the harness: `dataclasses`, `enum`,
  `threading` and `typing`. There is nothing to install, no key and no network, and
  every rule can be read in the code.
- In the example only, an entailment model judges a free-text answer:
  `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, under the MIT license, at a pinned
  revision, run on the CPU with `transformers` and `torch`. Both packages are in the
  dependency group `entailment`, so the harness, the checks and the tests do not
  install them. It needs no key. Its weights are downloaded on the first use.
- An eval is written as frozen Python data and functions, and not in a settings file. A
  calculation is already code, and a settings file would need a second language for it.
- A library, with no service and no general command line.
  `uv run --group entailment python -m example` runs the example's five reads.
- A daemon thread per call for the time-out. It works for any ordinary function, and it
  cannot keep the program from ending. `asyncio` would make every system under test
  asynchronous.
- `hatchling` to build the package when another project installs it from a version's
  git tag. It is needed for that build only, so the harness still needs no package at
  run time. It takes the package from the `eval_harness` folder where it is, with no
  move into a `src` folder.
- No database. A read returns its report as data, and `save_read_report.py` gives it
  as JSON text with the standard library's `json`. Where the text is kept is the
  caller's.
- `uv` to run the example and the tests. It is the Python tool in
  `docs/agents/CHECKS.md`.
- pytest, `ruff` and `ty` for the checks, as `docs/agents/CHECKS.md` gives for a Python
  backend. This repo has no frontend, so it sets up only that half.
- `npm run check` to run the checks, with `lefthook` for the pre-commit hook, as
  `docs/agents/CHECKS.md` names them. Node.js is needed for the checks only.
