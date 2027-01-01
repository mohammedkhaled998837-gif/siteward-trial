# Contributing

One change per commit, with a test that fails without the change.
Money and rate expectations are calculated by hand beside the test;
never copy a number out of the program's own output.

## Checks

CI's test job runs on Python 3.10, 3.11, 3.12 and 3.13. Install the
pinned tools, then run the same checks that job runs:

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
legs and covers the same lockfiles there. `coverage report` fails
below the 85% floor set in `pyproject.toml`. That file declares
Python 3.10 or newer; 3.10-3.13 are the versions CI tests.

CI also runs a package job on Python 3.12: it installs the package
into a clean virtual environment outside the repository
(`pip install .`), starts it on 127.0.0.1:18761 with a temporary
database, fetches the first page, and checks that the page says
"Siteward". A change that breaks packaging or first start fails CI
even when every check above passes.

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
