# Pattern syntax

Patterns match the entire filename stem, excluding its final extension. `{process}` formats a nonempty segment; `{skip}` preserves a nonempty segment. Literal separators match exactly, including case and whitespace. Optional blocks `[ ... ]` may be omitted or included; nesting is not supported. At least one process placeholder is required. Matches with more optional captures take precedence; distinct processed character spans at the best rank are ambiguous and rejected. The renderer preserves the pattern literals and skipped captures. The final case-only guard rejects non-case changes.

Examples:

| Pattern | Input | Output |
| --- | --- | --- |
| `{process}` | `a walk in paris.mp4` | `A Walk in Paris.mp4` |
| `{skip} - {process}` | `REF-001 - a walk in paris.mp4` | `REF-001 - A Walk in Paris.mp4` |
| `{process}[ ({skip})]` | `a walk (ref).mp4` | `A Walk (ref).mp4` |

## Fixed text (literals)

Any ordinary text outside placeholders and optional brackets is a literal. It must match exactly, including capitalization and spaces, and is never formatted. Brackets and braces are reserved syntax; there is no escape syntax.

| Pattern | Input | Result |
| --- | --- | --- |
| `Studio - {process}` | `Studio - a new day.mp4` | `Studio - A New Day.mp4` |
| `{process} - FINAL` | `a new day - FINAL.mp4` | `A New Day - FINAL.mp4` |
| `Studio[ ({process})] - [{skip} - ]{process}` | `Studio (jane doe) - REF-001 - a new day.mp4` | `Studio (Jane Doe) - REF-001 - A New Day.mp4` |
| `Studio - {process}` | `studio - a new day.mp4` | NO MATCH; unchanged |
| `{skip} - {process}` | `studio - collection - a new day.mp4` | AMBIGUOUS; unchanged |

## When a pattern does not match

NO MATCH means no complete interpretation exists. AMBIGUOUS means the highest-ranked interpretations disagree on the processed character spans. For the last example, either `collection - a new day` or `a new day` could be processed. The program does not guess. Both outcomes have separate counters and are not operational failures; other files continue.

## Optional literals

An optional block containing only literal text does not increase the optional-capture score. For `[REF - ]{process}`, `REF - a new day` can match with or without the prefix, so the processed spans differ and the result is ambiguous. Use `REF - {process}` when the prefix is required. The exact matched variant is retained for reconstruction. Equivalent matches that process identical spans may be resolved deterministically.
