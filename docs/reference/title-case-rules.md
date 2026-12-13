# Title Case Rules

**Version:** 0.16.1 — normative project specification.

## Purpose and editorial basis

Versatile Title Case Formatter uses deterministic, case-only capitalization inspired primarily by *The Chicago Manual of Style* (headline-style capitalization), with project-specific adaptations for filenames. This is not a claim of compliance with any particular edition or style guide. French mode is a custom title-case convention, not standard French title typography.

## R01 — Scope and invariants

Only `{process}` captures are formatted; `{skip}` captures and literal pattern separators are preserved. Extensions are preserved. No spelling correction, punctuation insertion, whitespace normalization, transliteration or grammatical parsing is intended. The filename plan rejects changes when the original and proposed stems differ after Python `lower()`. This guard is not a general Unicode equivalence guarantee: some Unicode case mappings change length and may be rejected.

## R02 — Rule precedence

1. Split the segment on whitespace and the punctuation listed below; retain delimiters.
2. For each nonempty token, test external uppercase and lowercase rules, in that order, using `casefold()` membership.
3. Format apostrophe-containing tokens using the language-specific apostrophe rule.
4. Capitalize the first token, tokens following reset punctuation, and the final token.
5. In English, apply the particle heuristic and the special `to` rule.
6. Lowercase language-specific exceptions; otherwise lowercase the token and uppercase its first character.
7. Apply custom-case entries to the resulting segment, longest entries first.

External uppercase/lowercase rules override positional capitalization. Custom-case substitutions run last and can overlap earlier token rules. They are not a general preserve-original-case feature.

## R03 — Tokenization and boundaries

Separators: whitespace, hyphen, en dash, em dash, slash, parentheses, braces, square brackets, colon, question mark, exclamation mark and period. Capitalization resets after `: ? ! . - – — / ( [ {`. Closing delimiters and whitespace do not reset capitalization. Commas and semicolons are token separators but do not trigger capitalization. Closing delimiters, commas and semicolons clear particle context. The first and last word rules apply separately to each processed capture. Hyphenated compounds are treated as separate tokens (e.g. `State-Of-The-Art Design`).

## English mode (`en`)

### R04 — Lowercase exceptions

`a`, `about`, `above`, `across`, `after`, `against`, `aka`, `along`, `among`, `an`, `and`, `around`, `as`, `at`, `before`, `behind`, `below`, `beneath`, `beside`, `between`, `beyond`, `but`, `by`, `despite`, `down`, `during`, `except`, `for`, `from`, `in`, `inside`, `into`, `like`, `near`, `nor`, `of`, `off`, `on`, `onto`, `or`, `out`, `outside`, `over`, `past`, `per`, `since`, `so`, `the`, `through`, `throughout`, `till`, `to`, `toward`, `towards`, `under`, `underneath`, `until`, `up`, `upon`, `via`, `vs`, `with`, `within`, `without`, `yet`, `yo`.

These are literal token exceptions, not grammatical categories. For example, `a walk in the park` becomes `A Walk in the Park`, while `a walk through the park` becomes `A Walk through the Park`.

### R05 — Verb particles

Particles: `around`, `away`, `back`, `down`, `in`, `off`, `on`, `out`, `over`, `up`.

Trigger verbs: `act`, `back`, `blow`, `break`, `bring`, `call`, `carry`, `check`, `come`, `cut`, `drop`, `end`, `fall`, `find`, `get`, `give`, `go`, `hang`, `hold`, `keep`, `kick`, `knock`, `lay`, `let`, `log`, `look`, `make`, `move`, `pick`, `pull`, `push`, `put`, `run`, `set`, `show`, `shut`, `sit`, `stand`, `stick`, `take`, `tear`, `throw`, `turn`, `wake`, `walk`, `work`.

A particle is capitalized after a trigger verb, directly or with one intervening object pronoun (`me`, `you`, `him`, `her`, `it`, `us`, `them`). A directly preceding trigger is not recognized when preceded by `a`, `an` or `the` (a limited noun-context guard). Otherwise the particle follows the exception list. Punctuation clears context. No inflection recognition or grammatical analysis is performed. Examples: `Turn On the Lights`, `Turn Me On Again`.

### R06 — The word `to`

In a non-boundary position, `to` becomes `To` after `come`, `go`, `walk`, `run`, `trip`, `journey`, `return`, `travel`, `drive`, or `fly`; otherwise it is lowercase. This lexical heuristic approximates directional uses, not grammatical infinitive detection. Examples: `Come To Me`, `I Want to Leave`.

### R07 — Apostrophes

Straight and curly apostrophes are retained. The first component is capitalized. Subsequent components are capitalized except English suffixes `s`, `t`, `re`, `ve`, `ll`, `d`, `m`, `n`, which are lowercased. Examples: `Don't Stop`, `She's Here`, `O’Neill`. Apostrophe handling precedes ordinary exception handling.

## R08 — French mode (`fr`)

Lowercase exceptions: `aka`, `au`, `aux`, `avec`, `c`, `ce`, `ces`, `cet`, `cette`, `chez`, `d`, `dans`, `de`, `des`, `du`, `en`, `et`, `j`, `l`, `la`, `le`, `les`, `m`, `n`, `ou`, `par`, `pour`, `qu`, `s`, `sans`, `sous`, `sur`, `t`, `un`, `une`, `vers`, `vs`, `à`.

No English particle or `to` heuristic is used. Each apostrophe-separated component is capitalized (e.g. `L’Amour`, `D’Artagnan`). This does not implement context-sensitive French elision or traditional French title capitalization. English contractions are not recognized in this mode.

## R09 — External rules

Files are optional UTF-8 text files, one entry per line. Blank lines and lines beginning with `#` after trimming are ignored. Leading and trailing whitespace is stripped. Missing files are treated as empty. Duplicate casefolded entries or read/decoding errors cause the affected file to be ignored with a warning. Cross-file exact casefolded conflicts between successfully loaded files are configuration errors; execution stops before any rename. Partial phrase overlaps are not detected by this validation.

| File | Matching | Output | Examples |
| --- | --- | --- | --- |
| `force_uppercase.txt` | Whole token, casefolded | Uppercase | NASA, BBC, USB, PDF |
| `force_lowercase.txt` | Whole token, casefolded | Lowercase | via, aka, vs |
| `force_custom_case.txt` | Case-insensitive regular-expression literal search | Exact spelling from rule | iPhone, eBay, macOS, GitHub, OpenAI, New York City |

Custom rules may span multiple tokens. Word boundaries are enforced at alphanumeric entry ends; punctuation-wrapped entries may match without those boundaries. Entries are applied sequentially (longest first; equal lengths retain file order), so overlapping entries can affect one another. Matching uses Python `re.IGNORECASE`, not full Unicode casefold equivalence. Replacement uses a callable, so literal backslashes are not interpreted as replacement escapes. Custom matching occurs after ordinary formatting, not directly on the original input. Acronyms and brand names are not automatically recognized. Examples are illustrative, not mandatory defaults.


## R10 — Examples and limits

| Rule | Input | Expected output |
| --- | --- | --- |
| R01 | `a  new day` | `A  New Day` |
| R02 | `via nasa` with lowercase via and uppercase NASA | `via NASA` |
| R03 | `a walk in; the park` | `A Walk in; the Park` |
| R03 | `the end: a new day` | `The End: A New Day` |
| R03 | `state-of-the-art design` | `State-Of-The-Art Design` |
| R04 | `a walk through the park` | `A Walk through the Park` |
| R05 | `a walk in the park` | `A Walk in the Park` |
| R05 | `turn me on again` | `Turn Me On Again` |
| R06 | `i want to leave` | `I Want to Leave` |
| R06 | `come to me` | `Come To Me` |
| R07 | `don't stop` | `Don't Stop` |
| R08 | `le voyage de l’amour` | `Le Voyage de L’Amour` |
| R09 | `IPHONE` with custom iPhone | `iPhone` |

These rules are lexical rather than grammatical. For example, `go in the house` produces `Go In the House`; the engine does not distinguish all prepositions from particles. French elisions are intentionally capitalized as described above. Custom casing can override token rules when phrases overlap. The case-only guard compares Python lowercase strings, not full Unicode normalization. See `tests/test_specification.py` for independent examples and the regression fixture for regression coverage.
