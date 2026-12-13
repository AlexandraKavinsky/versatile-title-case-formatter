# Configuration

| Setting | Purpose |
| --- | --- |
| `FOLDER_PATH` | Input directory (`Path(...)`); absolute paths recommended |
| `RECURSIVE` | Include subdirectories |
| `DRY_RUN` | Log proposed changes without changing media files |
| `LANGUAGE` | `en` or `fr` |
| `PATTERN` | Existing `{skip}`, `{process}`, optional `[ ... ]` syntax |
| `ALLOWED_EXTENSIONS` | Lowercase dotted extensions; empty set allows all |
| `RULES_DIR` | Optional rules; defaults to `rules/` beside the script |
| `LOG_DIR` | Required writable log directory, beside the script by default |

Example pattern: `{skip} - {skip} - {process}[ ({skip})]`. Only selected segments
change. The original last extension, including its capitalization, is preserved.
Pattern syntax is unchanged.

Dot-prefixed files/directories and Windows hidden attributes are always excluded.
Symlinks are excluded, including linked directories; the configured log directory
is excluded from discovery. Discovery errors stop the run instead of silently
omitting unreadable directories. Hidden files are excluded before counting.


`LOG_LEVEL` selects normal or debug journal detail.

## Choosing a folder

Windows and Unix-style paths work natively without platform-specific settings. Use the syntax of the operating system running Python. Spaces are supported.

```python
# Windows
FOLDER_PATH = Path(r"C:\My Files")
# Linux
FOLDER_PATH = Path("/home/user/My Files")
# Android / Termux
FOLDER_PATH = Path("/storage/emulated/0/My Files")
```

Files are always sorted. Recoverable per-file errors do not stop the run; unsafe or unverified states do. See [results](understanding-results.md).
