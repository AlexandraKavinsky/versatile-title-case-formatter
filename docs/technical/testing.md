# Testing

Run `python -m unittest discover -s tests -v` and `python -W error::SyntaxWarning -m compileall -q .`. Historical expected results are retained. Specification examples are independent of the regression fixture. Fault injection covers rename, recovery and journal failures. Ruff is a development-only tool: `ruff check .` and `ruff format --check .`. The CLI script must retain its executable permission on Linux (Git mode `100755`). On Windows, after staging files, use `git update-index --chmod=+x versatile_title_case_formatter.py`. Windows and Android require real platform validation; syntax checks are not runtime tests.

## Running validation

```sh
python -m pip install ruff==0.17.7
ruff check .
ruff format --check .
python -W error::SyntaxWarning -m compileall -q .
python -m unittest discover -s tests -v
```

`regression_cases.json` freezes 1,420 segment and 70 filename cases. The specification tests exercise individual rules and optional pattern reconstruction. Filesystem tests resolve their temporary directory root before use to match journal paths on Windows, including short (8.3) paths. They use temporary directories and fault injection; they do not rename the user's configured files. GitHub Actions runs on Linux and Windows with Python 3.10–3.14. Android external storage needs separate testing. Passing tests is not proof of all possible filesystem or linguistic behavior.
