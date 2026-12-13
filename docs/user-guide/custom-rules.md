# Custom casing rules

Open the text files in `rules/`. Add one entry per line; remove the leading `#` to activate an example. Uppercase and lowercase rules match whole tokens; custom case also supports phrases. Matching ignores case, and custom case applies the spelling you enter. Only processed segments are affected.

| File | Example | Result |
| --- | --- | --- |
| `force_uppercase.txt` | NASA | NASA |
| `force_lowercase.txt` | via | via |
| `force_custom_case.txt` | iPhone | iPhone |

Do not put the same entry in multiple files. Exact cross-file conflicts stop execution. Invalid individual files are ignored with a warning. See the [complete rules](../reference/title-case-rules.md).

## Editing and precedence

Save the files as UTF-8. Entries are trimmed; blank lines and lines beginning with `#` are ignored. Uppercase and lowercase rules apply before positional capitalization. Custom case is applied last, longest entry first. For example, enabling `iPhone` preserves that spelling even at the beginning of a title. Do not rely on overlapping phrases to be independent: substitutions run sequentially. Missing files are allowed; duplicate entries within a file cause that file to be ignored with a warning. Review warnings before enabling real renames.
