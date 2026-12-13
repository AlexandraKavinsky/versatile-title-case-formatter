#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Alexandra Kavinsky
# SPDX-License-Identifier: MIT

"""Apply configurable title case transformations to filenames."""

from __future__ import annotations

import ctypes
import errno
import json
import os
import re
import stat
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Final, Literal

APP_NAME: Final[str] = "Versatile Title Case Formatter"
APP_VERSION: Final[str] = "0.16.1"


# =============================================================================
# USER CONFIGURATION
# =============================================================================

FOLDER_PATH = Path("/path/to/your/files")
RECURSIVE = False

# Pattern usage:
#    {skip} preserves a segment exactly.
#    {process} applies formatting.
#    [ ... ] marks an optional block. Optional blocks cannot be nested.

# Example:
# PATTERN = "{skip} - {skip} - {process}[ ({skip})]"

PATTERN = "{process}"

DRY_RUN = True

LANGUAGE: Literal["en", "fr"] = "en"
ALLOWED_EXTENSIONS = {".mp4", ".mkv", ".jpg", ".png", ".webp", ".zip"}

RULES_DIR = Path(__file__).resolve().parent / "rules"
LOG_DIR = Path(__file__).resolve().parent / "logs"
LOG_LEVEL: Literal["normal", "debug"] = "normal"


# =============================================================================
# ENGLISH TITLE CASE RULES
# =============================================================================
# These are project-specific language conventions.
# Domain-specific vocabulary belongs in rules/.

PHRASAL_PARTICLES: Final[set[str]] = {
    "around",
    "away",
    "back",
    "down",
    "in",
    "off",
    "on",
    "out",
    "over",
    "up",
}

PHRASAL_VERB_TRIGGERS: Final[set[str]] = {
    "act",
    "back",
    "blow",
    "break",
    "bring",
    "call",
    "carry",
    "check",
    "come",
    "cut",
    "drop",
    "end",
    "fall",
    "find",
    "get",
    "give",
    "go",
    "hang",
    "hold",
    "keep",
    "kick",
    "knock",
    "lay",
    "let",
    "log",
    "look",
    "make",
    "move",
    "pick",
    "pull",
    "push",
    "put",
    "run",
    "set",
    "show",
    "shut",
    "sit",
    "stand",
    "stick",
    "take",
    "tear",
    "throw",
    "turn",
    "wake",
    "walk",
    "work",
}

EN_EXCEPTIONS: Final[set[str]] = {
    "a",
    "about",
    "above",
    "across",
    "after",
    "against",
    "aka",
    "along",
    "among",
    "an",
    "and",
    "around",
    "as",
    "at",
    "before",
    "behind",
    "below",
    "beneath",
    "beside",
    "between",
    "beyond",
    "but",
    "by",
    "despite",
    "down",
    "during",
    "except",
    "for",
    "from",
    "in",
    "inside",
    "into",
    "like",
    "near",
    "nor",
    "of",
    "off",
    "on",
    "onto",
    "or",
    "out",
    "outside",
    "over",
    "past",
    "per",
    "since",
    "so",
    "the",
    "through",
    "throughout",
    "till",
    "to",
    "toward",
    "towards",
    "under",
    "underneath",
    "until",
    "up",
    "upon",
    "via",
    "vs",
    "with",
    "within",
    "without",
    "yet",
    "yo",
}

EN_CONTRACTION_SUFFIXES: Final[frozenset[str]] = frozenset(
    {
        "s",
        "t",
        "re",
        "ve",
        "ll",
        "d",
        "m",
        "n",
    }
)


# =============================================================================
# FRENCH TITLE CASE RULES
# =============================================================================

FR_EXCEPTIONS: Final[set[str]] = {
    "aka",
    "au",
    "aux",
    "avec",
    "c",
    "ce",
    "ces",
    "cet",
    "cette",
    "chez",
    "d",
    "dans",
    "de",
    "des",
    "du",
    "en",
    "et",
    "j",
    "l",
    "la",
    "le",
    "les",
    "m",
    "n",
    "ou",
    "par",
    "pour",
    "qu",
    "s",
    "sans",
    "sous",
    "sur",
    "t",
    "un",
    "une",
    "vers",
    "vs",
    "à",
}


# =============================================================================
# TOKENIZATION
# =============================================================================

WORD_SEPARATORS: Final[str] = "-–—/(){}[]:!?.,;"

CAPITALIZATION_BOUNDARIES: Final[frozenset[str]] = frozenset(":?!.-–—/([{")

WORD_SPLIT_RE: Final[re.Pattern[str]] = re.compile(
    rf"(\s+|[{re.escape(WORD_SEPARATORS)}])"
)


# =============================================================================
# EXTERNAL DOMAIN RULES
# =============================================================================


@dataclass(frozen=True)
class DomainRules:
    force_uppercase: frozenset[str]
    force_lowercase: frozenset[str]
    force_custom_case: dict[str, str]


def _read_rule_lines(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    result = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            result.append(line)
    return result


def load_domain_rules(warn=None) -> DomainRules:
    """Load optional rule files; reject invalid files without partial application."""
    warn = warn or (lambda message: print(f"[WARNING] {message}", file=sys.stderr))
    parsed = {}
    for filename in (
        "force_uppercase.txt",
        "force_lowercase.txt",
        "force_custom_case.txt",
    ):
        path = RULES_DIR / filename
        try:
            lines = _read_rule_lines(path)
            folded = [value.casefold() for value in lines]
            if len(set(folded)) != len(folded):
                raise ValueError("Duplicate case-insensitive entries")
            parsed[filename] = lines
        except (OSError, UnicodeError, ValueError) as error:
            warn(f"{path}: {error}; ignoring this rules file")
            parsed[filename] = []
    upper = {x.casefold() for x in parsed["force_uppercase.txt"]}
    lower = {x.casefold() for x in parsed["force_lowercase.txt"]}
    force = {x.casefold(): x for x in parsed["force_custom_case.txt"]}
    # Reject duplicate keys across all rule categories before any rename.
    owners: dict[str, str] = {}
    for filename, entries in parsed.items():
        for entry in entries:
            key = entry.casefold()
            if key in owners:
                raise ValueError(
                    f"Conflicting casing rules for {entry!r}: {owners[key]}, {filename}"
                )
            owners[key] = filename
    return DomainRules(frozenset(upper), frozenset(lower), force)


# =============================================================================
# TITLE CASE ENGINE
# =============================================================================


def capitalize(word: str) -> str:
    """Uppercase the first character without changing the remaining characters."""
    return word[:1].upper() + word[1:] if word else word


def format_apostrophe_word(word: str, language: Literal["en", "fr"]) -> str:
    """Format contractions and names containing straight or curly apostrophes."""
    parts = re.split("(['’])", word)
    output: list[str] = []
    component_index = 0

    for part in parts:
        if part in {"'", "’"}:
            output.append(part)
            continue

        lowered = part.lower()
        if component_index == 0:
            output.append(capitalize(lowered))
        elif language == "en" and lowered in EN_CONTRACTION_SUFFIXES:
            output.append(lowered)
        else:
            output.append(capitalize(lowered))
        component_index += 1

    return "".join(output)


def apply_force_custom_case(text: str, rules: DomainRules) -> str:
    """Apply exact user-defined casing for domain-specific phrases.

    Matching is case-insensitive. Word-like entries use word boundaries; entries
    wrapped in punctuation, such as [TAG], are matched literally.
    """
    result = text
    entries = sorted(rules.force_custom_case.values(), key=len, reverse=True)
    for custom_form in entries:
        escaped = re.escape(custom_form)
        left = "(?<!\\w)" if custom_form[:1].isalnum() else ""
        right = "(?!\\w)" if custom_form[-1:].isalnum() else ""
        result = re.sub(
            left + escaped + right,
            lambda _match, replacement=custom_form: replacement,
            result,
            flags=re.IGNORECASE,
        )
    return result


def title_case_segment(
    text: str, language: Literal["en", "fr"], rules: DomainRules
) -> str:
    """Apply the title case rules to one selected text segment."""
    if not text:
        return text
    exceptions = EN_EXCEPTIONS if language == "en" else FR_EXCEPTIONS
    tokens = WORD_SPLIT_RE.split(text)
    word_indexes = [
        index
        for index, token in enumerate(tokens)
        if token and not WORD_SPLIT_RE.fullmatch(token)
    ]
    last_word_index = word_indexes[-1] if word_indexes else None

    output: list[str] = []
    force_capitalization = True
    previous_word: str | None = None
    preceding_word: str | None = None
    for index, token in enumerate(tokens):
        if token == "" or WORD_SPLIT_RE.fullmatch(token):
            output.append(token)
            if token.strip() in CAPITALIZATION_BOUNDARIES:
                force_capitalization = True
                preceding_word = previous_word = None
            elif token in {",", ";", ")", "]", "}"}:
                preceding_word = previous_word = None
            continue
        lowered = token.lower()
        folded = token.casefold()
        if folded in rules.force_uppercase:
            output.append(token.upper())
            preceding_word, previous_word = previous_word, lowered
            force_capitalization = False
            continue
        if folded in rules.force_lowercase:
            output.append(token.lower())
            preceding_word, previous_word = previous_word, lowered
            force_capitalization = False
            continue
        if "'" in token or "’" in token:
            output.append(format_apostrophe_word(token, language))
            preceding_word, previous_word = previous_word, lowered
            force_capitalization = False
            continue
        if force_capitalization:
            output.append(capitalize(lowered))
            preceding_word, previous_word = previous_word, lowered
            force_capitalization = False
            continue
        if index == last_word_index:
            output.append(capitalize(lowered))
            preceding_word, previous_word = previous_word, lowered
            continue
        if language == "en" and lowered in PHRASAL_PARTICLES:
            if (
                previous_word in PHRASAL_VERB_TRIGGERS
                and preceding_word not in {"a", "an", "the"}
            ) or (
                previous_word in {"me", "you", "him", "her", "it", "us", "them"}
                and preceding_word in PHRASAL_VERB_TRIGGERS
            ):
                output.append(capitalize(lowered))
            else:
                output.append(
                    lowered if lowered in EN_EXCEPTIONS else capitalize(lowered)
                )
            preceding_word, previous_word = previous_word, lowered
            continue
        if language == "en" and lowered == "to":
            output.append(
                "To"
                if previous_word
                in {
                    "come",
                    "go",
                    "walk",
                    "run",
                    "trip",
                    "journey",
                    "return",
                    "travel",
                    "drive",
                    "fly",
                }
                else "to"
            )
            preceding_word, previous_word = previous_word, lowered
            continue
        if lowered in exceptions:
            output.append(lowered)
            preceding_word, previous_word = previous_word, lowered
            continue
        output.append(capitalize(lowered))
        preceding_word, previous_word = previous_word, lowered
    return apply_force_custom_case("".join(output), rules)


def case_only_equivalent(before: str, after: str) -> bool:
    return before.lower() == after.lower()


# =============================================================================
# CUSTOM PATTERN PARSING AND MATCHING
# =============================================================================


@dataclass(frozen=True)
class Part:
    kind: Literal["literal", "skip", "process", "optional"]
    value: str | tuple[Part, ...]


def parse_pattern(pattern: str) -> tuple[Part, ...]:
    """Parse literals, placeholders and non-nested optional blocks; reject invalid syntax."""

    def parse_seq(i: int, stop: bool = False) -> tuple[list[Part], int]:
        parts = []
        literal = []

        def flush():
            if literal:
                parts.append(Part("literal", "".join(literal)))
                literal.clear()

        while i < len(pattern):
            if pattern.startswith("{skip}", i):
                flush()
                parts.append(Part("skip", ""))
                i += 6
            elif pattern.startswith("{process}", i):
                flush()
                parts.append(Part("process", ""))
                i += 9
            elif pattern[i] == "[":
                if stop:
                    raise ValueError("Nested optional blocks are not supported.")
                flush()
                inner, i = parse_seq(i + 1, True)
                parts.append(Part("optional", tuple(inner)))
            elif pattern[i] == "]":
                if not stop:
                    raise ValueError("Unmatched ']' in PATTERN.")
                flush()
                return (parts, i + 1)
            elif pattern[i] in "{}":
                raise ValueError(f"Unknown placeholder near: {pattern[i:]}")
            else:
                literal.append(pattern[i])
                i += 1
        if stop:
            raise ValueError("Unclosed optional block in PATTERN.")
        flush()
        return (parts, i)

    parts, _ = parse_seq(0)
    if not any(
        p.kind == "process"
        or (p.kind == "optional" and any(x.kind == "process" for x in p.value))
        for p in parts
    ):
        raise ValueError("PATTERN must contain at least one {process}.")
    return tuple(parts)


def expand_optionals(parts: tuple[Part, ...]) -> list[tuple[Part, ...]]:
    """Enumerate distinct concrete patterns in deterministic order."""
    variants = [()]
    for p in parts:
        if p.kind == "optional":
            inner = tuple(p.value)
            variants = [v for base in variants for v in (base, base + inner)]
        else:
            variants = [(*v, p) for v in variants]
    return list(dict.fromkeys(variants))


def _match_parts(
    stem: str, parts: tuple[Part, ...]
) -> list[tuple[tuple[str, str], ...]]:
    """Find all complete matches with nonempty captures for a concrete pattern."""
    results = []

    def rec(pi: int, pos: int, caps: tuple[tuple[str, str], ...]):
        if pi == len(parts):
            if pos == len(stem):
                results.append(caps)
            return
        p = parts[pi]
        if p.kind == "literal":
            lit = str(p.value)
            if stem.startswith(lit, pos):
                rec(pi + 1, pos + len(lit), caps)
            return
        next_literal = None
        for later in parts[pi + 1 :]:
            if later.kind == "literal" and later.value:
                next_literal = str(later.value)
                break
            if later.kind in {"skip", "process"}:
                break
        if next_literal is None:
            endpoints = (
                [len(stem)] if pi + 1 == len(parts) else range(pos + 1, len(stem) + 1)
            )
        else:
            endpoints = []
            search = pos + 1
            while True:
                found = stem.find(next_literal, search)
                if found < 0:
                    break
                endpoints.append(found)
                search = found + 1
        for end in endpoints:
            if end > pos:
                rec(pi + 1, end, (*caps, (p.kind, stem[pos:end])))

    rec(0, 0, ())
    return results


def match_pattern(
    stem: str, parts: tuple[Part, ...]
) -> tuple[
    Literal["match", "no_match", "ambiguous"],
    tuple[tuple[str, str], ...] | None,
    tuple[Part, ...],
]:
    """Select a complete match, retaining its exact expanded pattern.

    Prefer optional captures, then reject differing processed spans. Equal
    text at different positions is not sufficient to establish equivalence.
    """
    ranked = []
    base_count = sum(p.kind in {"skip", "process"} for p in parts)

    for variant in expand_optionals(parts):
        score = sum(p.kind in {"skip", "process"} for p in variant) - base_count
        for capture in _match_parts(stem, variant):
            position = 0
            values = iter(capture)
            spans = []
            for part in variant:
                if part.kind == "literal":
                    position += len(str(part.value))
                else:
                    kind, value = next(values)
                    if kind == "process":
                        spans.append((position, position + len(value)))
                    position += len(value)
            ranked.append((score, capture, variant, tuple(spans)))

    if not ranked:
        return "no_match", None, ()

    best = max(item[0] for item in ranked)
    candidates = [item for item in ranked if item[0] == best]
    if len({item[3] for item in candidates}) != 1:
        return "ambiguous", None, ()

    _, capture, variant, _ = candidates[0]
    return "match", capture, variant


def detect_unique(
    stem: str, parts: tuple[Part, ...]
) -> tuple[
    Literal["match", "no_match", "ambiguous"], tuple[tuple[str, str], ...] | None, str
]:
    """Return the match status and captures for regression comparisons."""
    status, capture, _ = match_pattern(stem, parts)
    return status, capture, ""


def rebuild_from_capture(
    capture: tuple[tuple[str, str], ...],
    rules: DomainRules,
    language: Literal["en", "fr"] | None = None,
) -> tuple[tuple[str, str], ...]:
    out = []
    for kind, value in capture:
        out.append(
            (
                kind,
                title_case_segment(
                    value, language if language is not None else LANGUAGE, rules
                )
                if kind == "process"
                else value,
            )
        )
    return tuple(out)


def render_parts(
    parts: tuple[Part, ...], capture: tuple[tuple[str, str], ...]
) -> str | None:
    """Render captures using the supplied concrete pattern or a compatible variant."""
    kinds = tuple((k for k, _ in capture))
    for variant in expand_optionals(parts):
        if tuple(p.kind for p in variant if p.kind != "literal") != kinds:
            continue
        vals = iter((v for _, v in capture))
        chunks = []
        for p in variant:
            chunks.append(str(p.value) if p.kind == "literal" else next(vals))
        return "".join(chunks)
    return None


# =============================================================================
# FILESYSTEM SAFETY
# =============================================================================


@dataclass(frozen=True)
class FormatPlan:
    source: Path
    target: Path
    conflict: bool = False


@dataclass
class Statistics:
    eligible: int = 0
    eligible_visited: int = 0
    previewed: int = 0
    unchanged: int = 0
    renamed: int = 0
    no_match: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)


class CriticalFileError(RuntimeError):
    """Stop: conflict, unverified identity, or ambiguous filesystem state."""


class LogFailure(RuntimeError):
    """Required execution records could not be persisted."""


def is_hidden(path: Path, root: Path) -> bool:
    """Check full paths, including parent directories, on every platform."""
    entries = (path, *path.parents)
    for entry in entries:
        if entry.name.startswith("."):
            return True
        if os.name == "nt" and entry.stat().st_file_attributes & 2:
            return True
        if entry == root:
            break
    return False


def iter_files(root: Path) -> list[Path]:
    """Discover visible regular files; never follow symlinks or mask IO errors."""
    files = []
    pending = [root]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                path = Path(entry.path)
                if is_hidden(path, root) or entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if RECURSIVE and path.resolve() != LOG_DIR.resolve():
                        pending.append(path)
                elif (
                    entry.is_file(follow_symlinks=False)
                    and path.resolve().parent != LOG_DIR.resolve()
                ):
                    files.append(path)
    files.sort(key=lambda path: (str(path).casefold(), str(path)))
    return files


def exact_name_exists(path: Path) -> bool:
    """Directory errors must propagate, never masquerade as absence."""
    with os.scandir(path.parent) as entries:
        return any(entry.name == path.name for entry in entries)


def casefold_name_exists(path: Path, *, excluding: str | None = None) -> bool:
    with os.scandir(path.parent) as entries:
        return any(
            entry.name != excluding and entry.name.casefold() == path.name.casefold()
            for entry in entries
        )


def target_has_conflict(source: Path, target: Path) -> bool:
    return casefold_name_exists(target, excluding=source.name)


def temporary_path_for(path: Path) -> Path:
    return path.with_name(f"{path.stem}_temp{path.suffix}")


def rename_no_replace(source: Path, target: Path) -> None:
    """Atomic no-clobber rename; no unsafe check-then-rename fallback.

    Windows os.rename refuses existing destinations.
    Linux (including Android) requires renameat2(RENAME_NOREPLACE) because ordinary rename overwrites.
    Missing libc/kernel/filesystem support raises an error before any fallback.
    """
    if os.name == "nt":
        os.rename(source, target)
        return
    if not sys.platform.startswith(("linux", "android")):
        raise OSError(errno.ENOTSUP, "Atomic no-replace rename unavailable")
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        renameat2 = libc.renameat2
    except AttributeError as error:
        raise OSError(errno.ENOTSUP, "libc has no renameat2; file retained") from error
    renameat2.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    renameat2.restype = ctypes.c_int
    if renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number), str(source), None, str(target))


def file_identity(path: Path) -> tuple[int, int, int, int]:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise CriticalFileError(f"Not a regular file: {str(path)!r}")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def verified_location(paths: tuple[Path, ...], identity: tuple) -> Path:
    """Exactly one candidate must exist and still identify the source file."""
    try:
        found = [path for path in paths if exact_name_exists(path)]
        valid = len(found) == 1 and file_identity(found[0]) == identity
    except OSError as error:
        raise CriticalFileError(
            f"Cannot inspect {[str(p) for p in paths]!r}: {error!r}"
        ) from error
    if not valid:
        raise CriticalFileError(
            f"Unverified file state; inspect: {[str(p) for p in paths]!r}"
        )
    return found[0]


def apply_case_format_safely(source: Path, target: Path, emit=None) -> None:
    """Retain original/temp/verified target; never undo earlier successes."""
    emit = emit or (lambda status, **fields: None)
    if source.parent == target.parent and source.name == target.name:
        return
    if source.parent != target.parent or not case_only_equivalent(
        source.name, target.name
    ):
        raise CriticalFileError("Only same-directory case changes are permitted")
    temp = temporary_path_for(source)
    paths = (source, temp, target)
    try:
        identity = file_identity(source)
        if not exact_name_exists(source):
            raise CriticalFileError(f"Original spelling absent: {str(source)!r}")
        if target_has_conflict(source, target) or casefold_name_exists(temp):
            raise CriticalFileError(
                f"Destination or temporary conflict: {str(target)!r}, {str(temp)!r}"
            )
        verified_location(paths, identity)
    except OSError as error:
        raise CriticalFileError(
            f"Cannot establish initial file state: {error!r}; inspect {paths!r}"
        ) from error
    try:
        emit("TEMP_START", current=str(source), temporary=str(temp))
        rename_no_replace(source, temp)
        if verified_location(paths, identity).name != temp.name:
            raise CriticalFileError(f"Temporary stage not verified: {str(temp)!r}")
        emit("TEMP_READY", current=str(temp), temporary=str(temp))
        # Only the reported second-stage EPERM is retried: three attempts total.
        for attempt in range(1, 4):
            if target_has_conflict(temp, target):
                raise CriticalFileError(
                    f"Destination conflict: {str(target)!r}; retained at {str(temp)!r}"
                )
            try:
                emit("TARGET_START", current=str(temp), attempt=attempt)
                rename_no_replace(temp, target)
                break
            except OSError as error:
                location = verified_location(paths, identity)
                if (
                    location.name != temp.name
                    or error.errno != errno.EPERM
                    or attempt == 3
                ):
                    raise
                delay = (0.1, 0.3)[attempt - 1]
                emit(
                    "RETRY",
                    current=str(temp),
                    attempt=attempt,
                    delay_seconds=delay,
                    error=repr(error),
                    errno=error.errno,
                )
                time.sleep(delay)
        if verified_location(paths, identity).name != target.name:
            raise CriticalFileError(f"Target not verified: {str(target)!r}")
        emit("TARGET_VERIFIED", current=str(target))
    except OSError as error:
        location = verified_location(paths, identity)
        if isinstance(error, FileExistsError):
            raise CriticalFileError(
                f"Unresolved conflict; file at {str(location)!r}; {error!r}"
            ) from error
        # A syscall may have moved the file despite returning an error. Preserve
        # its verified target but do not turn the failed operation into RENAMED.
        if location.name == temp.name:
            emit("RECOVERY_START", current=str(temp), error=repr(error))
            try:
                if casefold_name_exists(source):
                    raise CriticalFileError(
                        f"Recovery conflict; retained at {str(temp)!r}"
                    ) from error
                rename_no_replace(temp, source)
            except OSError as recovery_error:
                location = verified_location(paths, identity)
                emit(
                    "RECOVERY_ERROR",
                    current=str(location),
                    error=repr(recovery_error),
                    original_error=repr(error),
                )
                raise CriticalFileError(
                    f"Recovery failed; file at {str(location)!r}; "
                    f"original={error!r}; recovery={recovery_error!r}"
                ) from recovery_error
            if verified_location(paths, identity).name != source.name:
                raise CriticalFileError(
                    f"Recovery not verified; inspect {paths!r}"
                ) from error
            emit("RECOVERED", current=str(source))
        emit(
            "FILE_ERROR",
            current=str(location if location.name != temp.name else source),
            error=repr(error),
            errno=error.errno,
        )
        raise


# =============================================================================
# EXECUTION REPORTING
# =============================================================================


class ExecutionLog:
    """Durable rename journal and separate human-readable execution report."""

    def __init__(self):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.path = LOG_DIR / f"{stamp}.jsonl"
        self.file = self.path.open("x", encoding="utf-8")
        self.report_path = self.path.with_suffix(".log")
        self.root = FOLDER_PATH.resolve()

    def write(self, status: str, message: str = "", **fields) -> None:
        if LOG_LEVEL == "normal" and status in {
            "TEMP_READY",
            "TARGET_VERIFIED",
            "FILE_ERROR",
        }:
            return
        record = dict(
            time=datetime.now().astimezone().isoformat(timespec="milliseconds"),
            event=status,
            message=message,
            **fields,
        )
        try:
            self.file.write(json.dumps(record, ensure_ascii=True) + "\n")
            self.file.flush()
            os.fsync(self.file.fileno())
            self.write_report(status, message, fields)
        except OSError as error:
            raise LogFailure(
                f"Cannot persist {status} in {self.path}: {error!r}"
            ) from error

    def write_report(self, status, message, fields):
        def relative(value):
            if not value:
                return ""
            return repr(os.path.relpath(value, self.root))

        if status == "INFO":
            line = f"{message}\nFolder: {self.root}\nPattern: {PATTERN}\nLanguage: {LANGUAGE}\nDry run: {DRY_RUN}\n"
        elif status in {"RENAMED", "PLAN"}:
            if fields.get("conflict"):
                return
            label = "RENAMED" if status == "RENAMED" else "PREVIEW"
            line = f"[{label}] {relative(fields['original'])} -> {relative(fields['target'])}"
        elif status in {"NO_MATCH", "AMBIGUOUS"}:
            line = f"[{status}] {relative(fields['original'])}"
        elif status in {"ERROR", "FATAL", "WARNING", "RECOVERY_ERROR", "RECOVERED"}:
            line = f"[{status}] {relative(fields.get('original'))} {message or fields.get('error', '')}"
        elif status == "SUMMARY":
            line = "\nSummary\n-------\n" + "\n".join(summary_lines(fields))
        else:
            return
        with self.report_path.open(
            "a", encoding="utf-8", errors="backslashreplace"
        ) as report:
            report.write(line + "\n")

    def close(self):
        try:
            self.file.close()
        except OSError as error:
            raise LogFailure(f"Cannot close execution log: {error!r}") from error


# =============================================================================
# CONFIGURATION VALIDATION
# =============================================================================


def validate_common() -> None:
    if not FOLDER_PATH.exists():
        raise FileNotFoundError(f"Folder not found: {FOLDER_PATH}")
    if not FOLDER_PATH.is_dir():
        raise NotADirectoryError(f"Not a folder: {FOLDER_PATH}")
    if LOG_LEVEL not in {"normal", "debug"}:
        raise ValueError("LOG_LEVEL must be normal or debug.")
    if LANGUAGE not in {"en", "fr"}:
        raise ValueError('LANGUAGE must be "en" or "fr".')
    bad = {e for e in ALLOWED_EXTENSIONS if not e.startswith(".") or e != e.lower()}
    if bad:
        raise ValueError(f"Invalid ALLOWED_EXTENSIONS: {sorted(bad)}")


# =============================================================================
# SUMMARY
# =============================================================================


def summary_fields(s: Statistics) -> dict[str, int]:
    """Count disjoint outcomes; derive unvisited files from the eligible total."""
    counts = {
        "files": s.eligible,
        "renamed": s.renamed,
        "would_rename": s.previewed,
        "unchanged": s.unchanged,
        "no_match": len(s.no_match),
        "ambiguous": len(s.ambiguous),
        "failed": len(s.failures),
    }
    counts["not_processed"] = s.eligible - sum(
        value for key, value in counts.items() if key != "files"
    )
    assert counts["not_processed"] >= 0
    return counts


def summary_lines(counts: dict[str, int]) -> list[str]:
    labels = [
        ("Files", "files"),
        ("Would rename", "would_rename") if DRY_RUN else ("Renamed", "renamed"),
        ("Unchanged", "unchanged"),
        ("No match", "no_match"),
        ("Ambiguous", "ambiguous"),
        ("Failed", "failed"),
    ]
    if counts["not_processed"]:
        labels.append(("Not processed", "not_processed"))
    width = max(len(label) for label, _ in labels) + 3
    return [f"{label + ':':{width}}{counts[key]}" for label, key in labels]


def print_summary(s: Statistics) -> None:
    print("\nSummary\n-------")
    print("\n".join(summary_lines(summary_fields(s))), "\n")
    for reason, names in (("NO MATCH", s.no_match), ("AMBIGUOUS", s.ambiguous)):
        for name in names:
            print(f"[{reason}] {os.path.relpath(name, FOLDER_PATH.resolve())!r}")
    for reason, name in s.failures:
        print(f"[{reason}] {os.path.relpath(name, FOLDER_PATH.resolve())!r}")
    if DRY_RUN:
        print("\nNo files were modified.")


# =============================================================================
# RENAME PLANNING
# =============================================================================


def create_plan(
    path: Path, parts: tuple[Part, ...], rules: DomainRules, stats: Statistics
) -> FormatPlan | None:
    """Classify the filename or build a case-only plan and check destination conflicts."""
    status, capture, variant = match_pattern(path.stem, parts)
    if status != "match":
        outcomes = stats.no_match if status == "no_match" else stats.ambiguous
        outcomes.append(str(path))
        return None
    assert capture is not None
    changed = rebuild_from_capture(capture, rules, LANGUAGE)
    if changed == capture:
        stats.unchanged += 1
        return None
    body = render_parts(variant, changed)
    if body is None:
        raise RuntimeError(f"Cannot render matched filename: {path}")
    new_stem = body
    if not case_only_equivalent(path.stem, new_stem):
        stats.failures.append(("NOT CASE-ONLY", str(path)))
        return None
    target = path.with_name(new_stem + path.suffix)
    occupied = target_has_conflict(path, target)
    if occupied:
        stats.failures.append(("DESTINATION EXISTS", str(path)))
    return FormatPlan(path, target, occupied)


# =============================================================================
# EXECUTION
# =============================================================================


def print_header(root: Path) -> None:
    title = f"{APP_NAME} v{APP_VERSION}"
    print(f"\n{title}\n{'-' * len(title)}")
    print(
        f"Folder:     {str(root)!r}"
        if any(ord(c) < 32 for c in str(root))
        else f"Folder:     {root}"
    )
    print(f"Recursive:  {RECURSIVE}\nPattern:    {PATTERN}\n")
    if DRY_RUN:
        print("DRY RUN — No files will be modified.\n")


def discover_targets(root: Path, stats: Statistics) -> list[Path]:
    """Discover eligible files and reject reserved temporary names before mutation."""
    files = iter_files(root)
    targets = [
        p
        for p in files
        if not ALLOWED_EXTENSIONS or p.suffix.lower() in ALLOWED_EXTENSIONS
    ]
    stats.eligible = len(targets)
    leftovers = [str(p) for p in files if p.stem.casefold().endswith("_temp")]
    if leftovers:
        raise CriticalFileError(
            f"Reserved temporary files require manual inspection: {leftovers!r}"
        )
    return targets


def process_file(
    path: Path,
    parts: tuple[Part, ...],
    rules: DomainRules,
    stats: Statistics,
    log: ExecutionLog,
) -> None:
    """Plan and process one file, recording its outcome before continuing."""
    before = summary_fields(stats)
    plan = create_plan(path, parts, rules, stats)
    if len(stats.failures) > before["failed"] and plan is None:
        reason, name = stats.failures[-1]
        log.write("ERROR", reason, original=name)
    elif len(stats.no_match) > before["no_match"]:
        log.write("NO_MATCH", original=str(path))
    elif len(stats.ambiguous) > before["ambiguous"]:
        log.write("AMBIGUOUS", original=str(path))
    elif plan is None:
        log.write("UNCHANGED", original=str(path))
    if plan is None:
        return
    fields = {
        "sequence": stats.eligible_visited,
        "total": stats.eligible,
        "original": str(plan.source),
        "target": str(plan.target),
    }
    current = str(plan.source)

    def emit(status, **detail):
        nonlocal current
        current = detail.get("current", current)
        log.write(status, **fields, **detail)

    if DRY_RUN:
        if plan.conflict:
            emit("ERROR", error="Destination exists", critical=True, current=current)
            raise CriticalFileError(f"Destination exists: {plan.target!s}")
        emit("PLAN", conflict=False)
        stats.previewed += 1
        return
    emit("START", current=current)
    try:
        if plan.conflict:
            raise CriticalFileError(f"Destination exists: {plan.target!s}")
        apply_case_format_safely(plan.source, plan.target, emit)
    except OSError as error:
        stats.failures.append(
            (
                "PERMISSION DENIED"
                if error.errno in {errno.EACCES, errno.EPERM}
                else "ERROR",
                str(path),
            )
        )
        emit("ERROR", error=repr(error), errno=error.errno, current=current)
        return
    except CriticalFileError as error:
        emit(
            "ERROR",
            error=repr(error),
            critical=True,
            temporary=str(temporary_path_for(plan.source)),
        )
        raise
    emit("RENAMED", current=str(plan.target))
    stats.renamed += 1


def process_targets(
    targets: list[Path],
    parts: tuple[Part, ...],
    rules: DomainRules,
    stats: Statistics,
    log: ExecutionLog,
) -> None:
    """Continue recoverable errors; stop on uncertain state or logging failure."""
    interactive = sys.stdout.isatty()
    try:
        for path in targets:
            stats.eligible_visited += 1
            if interactive:
                print(
                    f"\rProcessing files... {stats.eligible_visited}/{stats.eligible}",
                    end="",
                    flush=True,
                )
            before = summary_fields(stats)
            try:
                process_file(path, parts, rules, stats, log)
            except (LogFailure, CriticalFileError, OSError) as error:
                # A file whose outcome could not be recorded is failed, not skipped.
                if isinstance(error, LogFailure):
                    stats.unchanged = before["unchanged"]
                    del stats.no_match[before["no_match"] :]
                    del stats.ambiguous[before["ambiguous"] :]
                if len(stats.failures) == before["failed"]:
                    reason = (
                        "LOGGING FAILURE"
                        if isinstance(error, LogFailure)
                        else "CRITICAL"
                    )
                    stats.failures.append((reason, str(path)))
                raise
    finally:
        if interactive and stats.eligible_visited:
            print()


def finish_report(log: ExecutionLog, stats: Statistics) -> None:
    """Display and persist the final outcome counts."""
    print_summary(stats)
    counts = summary_fields(stats)
    log.write(
        "SUMMARY",
        **counts,
    )


def run(
    log: ExecutionLog, root: Path, parts: tuple[Part, ...], rules: DomainRules
) -> int:
    """Discover eligible files, execute plans and return the documented exit code."""
    stats = Statistics()
    code = 0
    try:
        targets = discover_targets(root, stats)
        process_targets(targets, parts, rules, stats, log)
        if stats.failures:
            code = 1
        elif stats.no_match or stats.ambiguous:
            code = 4
    except (CriticalFileError, OSError, LogFailure) as error:
        code = 3
        print(f"[FATAL] {error}", file=sys.stderr)
        if not isinstance(error, LogFailure):
            log.write("FATAL", str(error), critical=True)
    finish_report(log, stats)
    return code


def main() -> int:
    """Validate settings, initialize reporting and close the journal on exit."""
    warnings = []
    try:
        validate_common()
        parts = parse_pattern(PATTERN)
        rules = load_domain_rules(warnings.append)
        root = FOLDER_PATH.resolve()
        log = ExecutionLog()
    except (OSError, ValueError) as error:
        print(f"[CONFIGURATION ERROR] {error}", file=sys.stderr)
        return 2
    code = 3
    try:
        print_header(root)
        log.write(
            "INFO",
            f"{APP_NAME} v{APP_VERSION}",
            folder=str(root),
            pattern=PATTERN,
            dry_run=DRY_RUN,
            log_path=str(log.path.resolve()),
        )
        for message in warnings:
            log.write("WARNING", message)
            print(f"[WARNING] {message}", file=sys.stderr)
        code = run(log, root, parts, rules)
    except LogFailure as error:
        code = 3
        print(f"[FATAL LOGGING] {error}", file=sys.stderr)
    finally:
        try:
            log.close()
        except LogFailure as error:
            print(f"[FATAL LOGGING] {error}", file=sys.stderr)
            code = 3
    return code


if __name__ == "__main__":
    raise SystemExit(main())
