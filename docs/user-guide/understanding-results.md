# Understanding results

Each eligible visible regular file belongs to exactly one final category:

| Result | Meaning |
| --- | --- |
| Renamed | Rename completed, verified and recorded |
| Would rename | Dry-run proposal, without mutation |
| Unchanged | Already correct |
| No match | Filename does not match the pattern |
| Ambiguous | Multiple incompatible interpretations; no rename |
| Failed | Operational error or safety rejection |
| Not processed | Not reached after a controlled stop |

Files is the sum of these categories. Renamed is replaced by Would rename in a dry run. Not processed is displayed only when nonzero. No match and Ambiguous are not operational failures; processing continues.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Completed without errors or inconclusive patterns |
| 1 | Completed with operational file errors |
| 2 | Invalid configuration or startup error |
| 3 | Critical stop, including logging failure |
| 4 | Completed with inconclusive patterns but no operational errors |

Code 1 takes precedence over 4; critical stops take precedence over both. Unexpected programming exceptions propagate. Abrupt termination may prevent a final summary.

The readable `.log` lists renamed, proposed, unmatched, ambiguous and failed files. The `.jsonl` journal records technical events. If a fatal error or `_temp` file is reported, inspect the journal and filesystem before running again. Earlier verified renames are not undone. A logging failure can leave a renamed file classified as Failed because completion could not be recorded reliably.
