# Reports and journals

The terminal displays progress and a summary. The `.log` report uses relative paths and one entry per recorded rename or dry-run proposal, plus inconclusive patterns and errors. Already-correct files are counted but not listed. Errors may include absolute paths for diagnosis. The companion `.jsonl` journal is retained in `LOG_DIR` for safety and auditability; it is not intended for routine reading. `LOG_LEVEL` controls journal detail, not report detail.

`START` precedes any rename. Stage/retry/recovery events explain intermediate
states. `RENAMED` is emitted only after final verification. `ERROR` terminates a
failed file; `FATAL` identifies a mandatory stop. A `START` without a corresponding
`RENAMED`/`ERROR` is unresolved, never successful. Inspect its three candidate
names. `SUMMARY` records `files`, `renamed`, `would_rename`, `unchanged`, `no_match`, `ambiguous`, `failed` and `not_processed`. `UNCHANGED`, `NO_MATCH` and `AMBIGUOUS` are distinct final events in both log levels. `ERROR` records operational or safety failures. A critical logging failure may prevent a final event or summary. Normal hidden exclusions do not produce warnings.

The same stream is the incremental success manifest: filter `event == "RENAMED"`
and use `target`. It remains usable after intervening errors. A dry run emits
`PLAN`, never `RENAMED`. No automatic movement to production is provided.
For example, print successful target paths as JSON strings:

```sh
python - 'logs/REPLACE-WITH-RUN.jsonl' <<'PY'
import json
import sys
with open(sys.argv[1], encoding='utf-8') as stream:
    for line_number, line in enumerate(stream, 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            print(f'Invalid/incomplete record at line {line_number}; inspect manually.', file=sys.stderr)
            continue
        if record.get('event') == 'RENAMED':
            print(json.dumps(record['target'], ensure_ascii=True))
PY
```

JSON escaping keeps quotes, newlines and non-UTF-8 Unix filename bytes unambiguous.
Keep the original log; an incomplete trailing line is not an event. Inspect the
current filesystem before manually moving files after an interruption or reboot.

Each retained record is written, flushed and `fsync`ed before the next operation. A sync failure stops immediately.  If a crash interrupts write/sync, the most recent
record may be incomplete, absent, or present without a confirmed completed sync.
A complete `RENAMED` line means target verification occurred; the line alone
cannot prove that its subsequent `fsync` returned. File sync does not guarantee
survival of kernel crashes, power loss, lying hardware or log-directory metadata
loss. Rename directory metadata is not explicitly synced. These records verify
observed runtime state, not permanent hardware-level durability.
