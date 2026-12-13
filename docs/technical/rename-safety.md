# Rename safety

Every changed file goes through `Original Filename_temp.ext`, then its target.
Two stages avoid relying on a direct case-only rename on case-insensitive storage.
No filesystem-wide case-sensitivity guess is used. Exact directory entry spelling
and source identity (device, inode, size, modification time) are checked between
stages. The temporary suffix is reserved. Any visible regular file ending in
`_temp` before its last extension, even with a normally excluded extension, stops
the run before the first rename. Inspect these files manually; no automatic
replay or batch reversal is performed.

Each individual filesystem rename refuses an existing destination atomically:
Windows uses `os.rename`; Linux/Android use libc `renameat2(RENAME_NOREPLACE)` via
stdlib `ctypes`. This is necessary because Unix `os.rename` can overwrite a file
created after a preliminary existence check. If libc, kernel or filesystem lack
support, an explicit error retains the file at a verified location. There is no
unsafe fallback, no copy/delete fallback, and no hard-link requirement.

Only second-stage `EPERM` is retried, with at most three attempts and delays of
0.1 and 0.3 seconds. The temporary state and destination are checked on every
retry. This is a bounded accommodation for intermittent errors,
not a claim that `EPERM` generally means a transient error. Persistent errors
remain errors. Other error codes and first-stage/recovery errors are not retried.

If possible, a failed operation returns its own temporary file to the original
name using the same no-overwrite operation. Earlier successes are untouched.
Unverified state, conflicts, failed recovery or required logging failure always
stop processing. A retained `_temp` file is reported with its path. A syscall
error after a move does not produce a success record even if the target survives.

See [results and exit codes](../user-guide/understanding-results.md) for the execution outcome contract.
