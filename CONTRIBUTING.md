# Contributing

One change per commit, with a test that fails without the change.
Money and rate expectations are calculated by hand beside the test;
never copy a number out of the program's own output.

## Checks

Install the pinned tools, then run the same checks CI runs:

```sh
python -m pip install -r requirements.lock -r requirements-dev.lock
ruff check siteward tests
ruff format --check siteward tests
mypy --strict siteward
python -m pip check
uv lock --check
pip-audit -r requirements.lock -r requirements-dev.lock
pylint --disable=all --enable=duplicate-code --min-similarity-lines=12 siteward
coverage run -m unittest discover -s tests
coverage report
```

`pip-audit` needs Python 3.11 or newer; CI runs it on the 3.11-3.13
legs and covers the same lockfiles there. The program itself supports
Python 3.10-3.13.

## Rules that do not bend

- A rule, rate, limit or date the program enforces needs a named
  source beside it in `docs/`, or it is a setting the user fills in.
  Nothing is invented and no default is hidden.
- Everything entered from a screen can be corrected or undone from
  a screen. Printed lines sum to the printed total.
- An import names every wrong line once, with its line number, and
  never reports success while entering nothing.
- Program text is English. Arabic stays only where the program reads
  Arabic data, and in the tests proving that reading.
