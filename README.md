# Versatile Title Case Formatter

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue) ![License MIT](https://img.shields.io/badge/License-MIT-green)

A standalone Python utility for advanced, customizable title case formatting and safe batch renaming of files.

Unlike basic title case converters, Versatile combines context-aware capitalization rules, flexible filename patterns and customizable casing conventions. Format entire filenames or precisely selected segments using a simple, human-readable pattern syntax — no regular expressions required.

## Features

- **Advanced title casing** — context-sensitive word capitalization, phrasal-verb heuristics, apostrophes, contractions, punctuation and language-specific exceptions.
- **English and French** — Chicago-inspired English capitalization and a custom French title case convention.
- **Intuitive filename patterns** — format the entire filename or selected segments, preserve identifiers and fixed text, and handle optional sections without writing regular expressions.
- **Custom casing rules** — force uppercase, lowercase or exact capitalization for specific words and, for exact casing, phrases.
- **Safe renaming** — verified, no-overwrite renames. Files with non-matching or ambiguous patterns are safely skipped and left unchanged.
- **Dry-run preview** — review proposed changes before renaming anything.
- **Batch processing** — filter by file extension and optionally include subdirectories.
- **Clear results** — concise execution summary, readable reports and technical recovery journals.
- **Cross-platform** — Windows, Linux and Android via Termux, subject to filesystem support.
- **No external dependencies** — Python 3.10+ and its standard library only.

## Quick start

### 1. Download and prepare

- Install Python 3.10 or later if not already installed.
- Download and extract the source archive (on GitHub, select **Code → Download ZIP**).
- Keep the script and the `rules/` directory together.
- Create a test folder containing copies of a few files.

### 2. Configure

Open `versatile_title_case_formatter.py` in a plain-text editor and locate the **USER CONFIGURATION** section near the top.

Set `FOLDER_PATH` to your test folder. Choose the example appropriate for your operating system and replace the path with your own. Paths containing spaces are supported.

**Windows**

```python
FOLDER_PATH = Path(r"C:\Users\User\My Files")
```

**Linux**

```python
FOLDER_PATH = Path("/home/user/My Files")
```

On Android/Termux, use the same Unix-style syntax with your actual storage path, for example `/storage/emulated/0/My Files`. Termux may require storage access (`termux-setup-storage`).

Set the remaining options:

```python
RECURSIVE = False
PATTERN = "{process}"
DRY_RUN = True
LANGUAGE = "en"
ALLOWED_EXTENSIONS = {".mp4", ".mkv", ".jpg", ".pdf"}
```

- `PATTERN = "{process}"` applies title case to the entire filename, excluding its final extension.
- Set `RECURSIVE = True` to include subdirectories.
- Use `LANGUAGE = "en"` for English or `"fr"` for French.
- Adjust `ALLOWED_EXTENSIONS` to the file types you want to process, using lowercase extensions with a leading dot. Use `ALLOWED_EXTENSIONS = set()` for all file types.
- Keep `DRY_RUN = True` for the first run.

Save the script.

### 3. Preview

Open a terminal in the extracted folder and run:

```sh
python versatile_title_case_formatter.py
```

Use `python3` if your system uses that command instead. On Windows, `py -3` is another option.

Review the console summary and the timestamped report in the automatically created `logs/` directory next to the script. No input files are renamed in dry-run mode.

### 4. Apply

Once you are satisfied with the preview, set `DRY_RUN = False`, save the script and run the same command again. Verify the resulting filenames.

## Examples

### Format the entire filename

Pattern: `{process}`

```text
a walk in the park.pdf
→ A Walk in the Park.pdf
```

### Preserve an identifier

Pattern: `{skip} - {process}`

```text
REF-001 - a journey through time.pdf
→ REF-001 - A Journey through Time.pdf
```

### Handle optional sections

Pattern: `{process}[ ({skip})]`

```text
a walk in the park (REF-001).pdf
→ A Walk in the Park (REF-001).pdf

a journey through time.pdf
→ A Journey through Time.pdf
```

### Pattern syntax at a glance

| Syntax | Purpose |
| --- | --- |
| `{process}` | Apply title case to a segment. |
| `{skip}` | Preserve a segment exactly as written. |
| `[ ... ]` | Mark an optional section. |
| Literal text | Match and preserve fixed text exactly. |

Patterns match the entire filename stem. The original final extension is preserved. Non-matching filenames and ambiguous matches are left untouched; processing continues with the remaining files.

## Custom casing rules

Add your own exceptions in the text files located in `rules/`, one entry per line.

| File | Examples |
| --- | --- |
| `force_uppercase.txt` | API, PDF, NASA |
| `force_lowercase.txt` | via, vs |
| `force_custom_case.txt` | iPhone, JavaScript, OpenAI |

Matching ignores case. For custom case, the capitalization specified in the rule file is applied exactly. For example, `IPHONE` and `iphone` become `iPhone` when that custom rule is enabled and the match is within a processed segment.

The supplied rule files contain commented-out examples; remove the leading `#` to enable an example or add your own entry. Do not define the same entry in multiple rule files.

## Safety and limitations

- Existing files are not overwritten. Renames use a verified two-stage protocol.
- Test on disposable copies first, and keep a backup of important files.
- Do not run multiple instances against the same directory or allow other programs to modify the files during execution.
- Title case rules are deterministic heuristics, not full grammatical analysis or strict compliance with a particular style guide.
- Rename support depends on the operating system and filesystem, especially on Android external storage.

## Documentation

**User guide**

- [Getting started](docs/user-guide/getting-started.md)
- [Configuration](docs/user-guide/configuration.md)
- [Filename patterns](docs/user-guide/patterns.md)
- [Custom casing rules](docs/user-guide/custom-rules.md)
- [Understanding results](docs/user-guide/understanding-results.md)

**Reference**

- [Title case rules](docs/reference/title-case-rules.md)
- [Platform compatibility](docs/reference/platform-compatibility.md)

**Technical documentation**

- [Architecture](docs/technical/architecture.md)
- [Rename safety](docs/technical/rename-safety.md)
- [Execution journal](docs/technical/execution-journal.md)
- [Testing](docs/technical/testing.md)

## Maintenance

This project is shared as-is. Bug reports and suggestions are welcome, but there is no commitment to ongoing maintenance, technical support or scheduled releases.

## License

[MIT](LICENSE) — Alexandra Kavinsky.
