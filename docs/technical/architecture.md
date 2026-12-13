# Architecture

The application is a standalone Python module with no runtime dependencies outside the standard library.

| Stage | Responsibility |
| --- | --- |
| Configuration | Validate paths, language, extensions, pattern and external rules before processing. |
| Discovery | Enumerate visible regular files, sort deterministically, reject reserved temporary names. |
| Pattern matching | Expand optional blocks, enumerate full matches, rank by optional captures and compare processed spans. Retain the selected variant. |
| Title case | Transform only process captures using token rules and custom substitutions. |
| Planning | Rebuild the exact variant, enforce the lowercase-equivalence guard and check destination conflicts. |
| Execution | Preview or perform verified no-overwrite renames. |
| Reporting | Record outcomes and technical events, derive the summary and exit code. |

`main()` owns configuration and journal lifetime. `run()` coordinates discovery, processing and reporting. `process_targets()` handles progress and critical stops; `process_file()` handles individual outcomes. Pattern and language functions do not mutate files. The rename primitive is independent of the linguistic engine. Module-level settings remain intentional for straightforward script configuration.

See [rename safety](rename-safety.md) and [journal](execution-journal.md) for the operational contracts.
