# Versatile Title Case Formatter

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue) ![License MIT](https://img.shields.io/badge/License-MIT-green)

A standalone Python utility for configurable, selective title case formatting of filenames, with verified no-overwrite renaming. Format a whole filename or just selected segments while retaining identifiers, separators and extensions.

## Example

Pattern: `{skip} - {process}`

```text
REF-001 - a walk in the park.mp4
REF-001 - A Walk in the Park.mp4
```

## Features

- Selective formatting with configurable patterns and optional segments.
- English and French title case conventions, inspired by Chicago with project-specific adaptations.
- Custom uppercase, lowercase and exact casing rules.
- Recursive discovery, dry-run previews and non-overwriting renames.
- Human-readable execution reports and durable technical journals.
- Standard library only; Python 3.10+.

## Quick start

Requires Python 3.10 or later. Intended platforms: Windows, Linux and Android/Termux. No runtime packages are required.

1. Download and extract the source archive.
2. Edit `FOLDER_PATH`, `PATTERN` and `ALLOWED_EXTENSIONS` at the top of the script.
3. Keep `DRY_RUN = True` and run:

```sh
python versatile_title_case_formatter.py
```

4. Review the report in `logs/`, then set `DRY_RUN = False` to apply the changes.

See the [step-by-step guide](docs/user-guide/getting-started.md).

## Safety and limitations

Test on disposable copies first. Keep a backup of important files and prevent concurrent changes to the input directory. Renames use a two-stage, no-overwrite protocol; ambiguous patterns are left untouched. The language rules are deterministic heuristics, not full grammatical analysis or strict Chicago compliance. Filesystem support varies, particularly on Android external storage. See [platform compatibility](docs/reference/platform-compatibility.md) and [rename safety](docs/technical/rename-safety.md).

## Documentation

- User guide: [Getting started](docs/user-guide/getting-started.md), [configuration](docs/user-guide/configuration.md), [patterns](docs/user-guide/patterns.md), [custom rules](docs/user-guide/custom-rules.md), [results](docs/user-guide/understanding-results.md).
- Reference: [Title case rules](docs/reference/title-case-rules.md), [platform compatibility](docs/reference/platform-compatibility.md).
- Technical: [Architecture](docs/technical/architecture.md), [rename safety](docs/technical/rename-safety.md), [journal](docs/technical/execution-journal.md), [testing](docs/technical/testing.md).

## Tests

```sh
python -m unittest discover -s tests -v
```

## Maintenance

This project is shared as-is. Bug reports and suggestions are welcome, but there is no commitment to ongoing maintenance, technical support or scheduled releases.

## License

[MIT](LICENSE) — Alexandra Kavinsky.
