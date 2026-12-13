"""Synthetic regression and real-directory fault-injection tests; stdlib only."""

import contextlib
import errno
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "formatter", ROOT / "versatile_title_case_formatter.py"
)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class TransformationRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = json.loads(
            (ROOT / "tests/regression_cases.json").read_text(encoding="utf-8")
        )

    def test_1420_original_segment_results(self):
        for lang, rs, text, expected in self.baseline["segments"]:
            with self.subTest(language=lang, text=text):
                rules = m.DomainRules(
                    frozenset(rs["upper"]), frozenset(rs["lower"]), rs["force"]
                )
                self.assertEqual(m.title_case_segment(text, lang, rules), expected)

    def test_70_original_filename_results(self):
        with patch.object(m, "RULES_DIR", ROOT / "rules"):
            rules = m.load_domain_rules()
        for (
            pattern,
            name,
            lang,
            expected_status,
            expected_capture,
            expected,
        ) in self.baseline["files"]:
            with (
                self.subTest(pattern=pattern, name=name, language=lang),
                patch.object(m, "LANGUAGE", lang),
            ):
                p = Path(name)
                parts = m.parse_pattern(pattern)
                status, capture, variant = m.match_pattern(p.stem, parts)
                self.assertEqual(status, expected_status)
                self.assertEqual(json.loads(json.dumps(capture)), expected_capture)
                result = (
                    None
                    if capture is None
                    else m.render_parts(variant, m.rebuild_from_capture(capture, rules))
                    + p.suffix
                )
                self.assertEqual(result, expected)


class FilesystemTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        # Windows temporary directories may use short (8.3) path names.
        # Match the resolved root used by the execution journal.
        self.base = Path(self.directory.name).resolve()
        self.media = self.base / "media"
        self.media.mkdir()
        self.logs = self.base / "logs"
        self.rules = self.base / "rules"
        probe = self.media / "sensitivity-probe"
        probe.touch()
        self.case_sensitive = not (self.media / "SENSITIVITY-PROBE").exists()
        probe.unlink()
        self.stack = contextlib.ExitStack()
        for key, value in {
            "FOLDER_PATH": self.media,
            "LOG_DIR": self.logs,
            "RULES_DIR": self.rules,
            "PATTERN": "{process}",
            "DRY_RUN": False,
            "RECURSIVE": True,
            "ALLOWED_EXTENSIONS": {".mp4"},
        }.items():
            self.stack.enter_context(patch.object(m, key, value))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.real_rename = m.rename_no_replace

    def tearDown(self):
        self.stack.close()
        self.directory.cleanup()

    def make(self, name, content=b"payload"):
        path = self.media / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def records(self):
        paths = sorted(self.logs.glob("*.jsonl"))
        return (
            [json.loads(line) for line in paths[-1].read_text().splitlines()]
            if paths
            else []
        )

    def assert_content(self, name, content=b"payload"):
        self.assertEqual((self.media / name).read_bytes(), content)

    def fault(self, stages, number=errno.EIO):
        calls = []

        def rename(src, dst):
            calls.append((src.name, dst.name))
            if len(calls) in stages:
                raise OSError(
                    number, "injected filesystem failure", str(src), None, str(dst)
                )
            self.real_rename(src, dst)

        return rename, calls

    def test_concise_summary_and_unmatched_exit(self):
        self.make("Studio - hello.mp4")
        self.make("unmatched.mp4")
        self.make("ignored.jpg")
        output = io.StringIO()
        with (
            patch.object(m, "PATTERN", "{skip} - {process}"),
            contextlib.redirect_stdout(output),
        ):
            self.assertEqual(m.main(), 4)
        self.assertIn("Files:      2", output.getvalue())
        self.assertIn("Renamed:    1", output.getvalue())
        self.assertIn("Failed:     0", output.getvalue())
        self.assertIn("[NO MATCH]", output.getvalue())
        self.assertNotIn("[RENAMED]", output.getvalue())
        self.assertEqual(self.records()[-1]["not_processed"], 0)

    def test_distinct_outcomes_and_exit_priority(self):
        for name in (
            "REF - hello.mp4",
            "REF - Already Correct.mp4",
            "unmatched.mp4",
            "REF - extra - title.mp4",
            "REF - zebra.mp4",
        ):
            self.make(name)

        def rename(src, dst):
            if src.name == "REF - zebra.mp4":
                raise OSError(errno.EIO, "injected error")
            self.real_rename(src, dst)

        with (
            patch.object(m, "PATTERN", "{skip} - {process}"),
            patch.object(m, "rename_no_replace", rename),
        ):
            self.assertEqual(m.main(), 1)
        records = self.records()
        counts = records[-1]
        for key in ("renamed", "unchanged", "no_match", "ambiguous", "failed"):
            self.assertEqual(counts[key], 1, key)
        self.assertEqual(counts["files"], 5)
        self.assertEqual(counts["not_processed"], 0)
        for event in ("RENAMED", "UNCHANGED", "NO_MATCH", "AMBIGUOUS", "ERROR"):
            self.assertEqual(sum(r["event"] == event for r in records), 1)

    def test_ambiguous_dry_run_is_not_failure(self):
        self.make("REF - extra - title.mp4")
        self.make("REF - hello.mp4")
        with (
            patch.object(m, "PATTERN", "{skip} - {process}"),
            patch.object(m, "DRY_RUN", True),
        ):
            self.assertEqual(m.main(), 4)
        counts = self.records()[-1]
        self.assertEqual(counts["ambiguous"], 1)
        self.assertEqual(counts["would_rename"], 1)
        self.assertEqual(counts["renamed"], 0)
        self.assertEqual(counts["failed"], 0)
        self.assert_content("REF - hello.mp4")

    def test_unchanged_logging_failure_has_one_outcome(self):
        self.make("Already Correct.mp4")
        self.make("zebra.mp4")
        real_write = m.ExecutionLog.write

        def write(log, status, message="", **fields):
            if status == "UNCHANGED":
                raise m.LogFailure("injected logging failure")
            real_write(log, status, message, **fields)

        with patch.object(m.ExecutionLog, "write", write):
            self.assertEqual(m.main(), 3)
        counts = self.records()[-1]
        self.assertEqual(counts["unchanged"], 0)
        self.assertEqual(counts["failed"], 1)
        self.assertEqual(counts["not_processed"], 1)
        self.assert_content("zebra.mp4")

    def test_readable_report_uses_relative_paths(self):
        self.make("nested/hello.mp4")
        self.assertEqual(m.main(), 0)
        report = next(self.logs.glob("*.log")).read_text(encoding="utf-8")
        lines = [line for line in report.splitlines() if line.startswith("[RENAMED]")]
        self.assertEqual(len(lines), 1)
        self.assertIn("hello.mp4", lines[0])
        self.assertIn("Hello.mp4", lines[0])
        self.assertNotIn(str(self.media), lines[0])
        self.assertIn("Renamed:    1", report)

    def test_debug_retains_stage_confirmations(self):
        self.make("hello.mp4")
        with patch.object(m, "LOG_LEVEL", "debug"):
            self.assertEqual(m.main(), 0)
        self.assertIn("TEMP_READY", [r["event"] for r in self.records()])
        self.assertIn("TARGET_VERIFIED", [r["event"] for r in self.records()])

    def test_normal_retains_recovery_intent(self):
        self.make("hello.mp4")
        self.assertEqual(m.main(), 0)
        events = [r["event"] for r in self.records()]
        self.assertEqual(
            events,
            ["INFO", "START", "TEMP_START", "TARGET_START", "RENAMED", "SUMMARY"],
        )

    def test_ordinary_and_case_only_rename_and_identity(self):
        src = self.make("a NIGHT of great music (jane doe).mp4")
        identity = m.file_identity(src)
        self.assertEqual(m.main(), 0)
        target = self.media / "A Night of Great Music (Jane Doe).mp4"
        self.assertEqual(m.file_identity(target), identity)
        self.assertFalse(m.exact_name_exists(src))
        self.assertEqual([r["event"] for r in self.records()].count("RENAMED"), 1)

    def test_native_no_replace_ordinary_name(self):
        src = self.make("source.mp4")
        target = self.media / "different.mp4"
        m.rename_no_replace(src, target)
        self.assert_content("different.mp4")
        self.assertFalse(m.exact_name_exists(src))

    def test_already_correct(self):
        self.make("Already Correct.mp4")
        self.assertEqual(m.main(), 0)
        self.assertFalse(any(r["event"] == "START" for r in self.records()))
        self.assertEqual(self.records()[-1]["unchanged"], 1)

    def test_missing_directory_and_individual_rule_files(self):
        self.assertEqual(m.load_domain_rules().force_custom_case, {})
        self.rules.mkdir()
        (self.rules / "force_custom_case.txt").write_text("iPhone\n")
        self.make("iphone.mp4")
        self.assertEqual(m.main(), 0)
        self.assert_content("iPhone.mp4")
        self.assertFalse(any(r["event"] == "WARNING" for r in self.records()))

    def test_malformed_file_rejected_whole_and_logged(self):
        self.rules.mkdir()
        (self.rules / "force_custom_case.txt").write_text("iPhone\nIPHONE\n")
        self.make("iphone.mp4")
        self.assertEqual(m.main(), 0)
        self.assert_content("Iphone.mp4")
        self.assertEqual(sum(r["event"] == "WARNING" for r in self.records()), 1)

    def test_unreadable_rules_and_invalid_encoding(self):
        self.rules.mkdir()
        (self.rules / "force_custom_case.txt").write_bytes(b"\xff")
        warnings = []
        self.assertEqual(m.load_domain_rules(warnings.append).force_custom_case, {})
        self.assertEqual(len(warnings), 1)
        original = m._read_rule_lines

        def read(path):
            if path.name == "force_uppercase.txt":
                raise PermissionError(errno.EACCES, "injected unreadable rules")
            return original(path)

        with patch.object(m, "_read_rule_lines", read):
            self.make("hello world.mp4")
            self.assertEqual(m.main(), 0)
        self.assertEqual(sum(r["event"] == "WARNING" for r in self.records()), 2)

    def test_rule_conflict_stops_before_rename(self):
        self.rules.mkdir()
        (self.rules / "force_uppercase.txt").write_text("NASA\n")
        (self.rules / "force_lowercase.txt").write_text("nasa\nother\n")
        (self.rules / "force_custom_case.txt").write_text("iPhone\n")
        self.make("nasa.mp4")
        with self.assertRaises(ValueError):
            m.load_domain_rules()
        self.assertEqual(m.main(), 2)
        self.assert_content("nasa.mp4")
        self.assertFalse(self.records())

    def test_hidden_files_directories_and_symlinks_excluded(self):
        self.make(".hidden.mp4")
        self.make(".hidden-dir/lower case.mp4")
        self.make("visible/lower case.mp4")
        if hasattr(os, "symlink"):
            # Hidden-file assertions still run without symlink privileges.
            with contextlib.suppress(OSError):
                (self.media / "link.mp4").symlink_to(self.media / ".hidden.mp4")
        self.assertEqual(m.main(), 0)
        self.assert_content(".hidden.mp4")
        self.assert_content(".hidden-dir/lower case.mp4")
        self.assert_content("visible/Lower Case.mp4")
        self.assertEqual(self.records()[-1]["files"], 1)

    def test_windows_hidden_attribute_simulation_uses_full_paths(self):
        from types import SimpleNamespace

        src = self.make("sub/lower.mp4")
        inspected = []

        def info(path):
            inspected.append(path)
            return SimpleNamespace(st_file_attributes=2 if path == src.parent else 0)

        with patch.object(m.os, "name", "nt"), patch.object(type(src), "stat", info):
            self.assertTrue(m.is_hidden(src, self.media))
        self.assertEqual(inspected, [src, src.parent])

    def test_collision_is_fatal(self):
        if not self.case_sensitive:
            self.skipTest("Needs distinct case-variant siblings")
        self.make("hello.mp4", b"original")
        self.make("Hello.mp4", b"destination")
        self.make("zebra.mp4")
        self.assertEqual(m.main(), 3)
        self.assert_content("hello.mp4", b"original")
        self.assert_content("Hello.mp4", b"destination")
        self.assert_content("zebra.mp4")

    def test_native_collision_no_overwrite_including_broken_symlink(self):
        for kind in ("file", "symlink"):
            with self.subTest(kind=kind):
                src = self.make("source.mp4", b"source")
                dst = self.media / "occupied.mp4"
                if kind == "file":
                    dst.write_bytes(b"destination")
                else:
                    try:
                        dst.symlink_to(self.media / "absent")
                    except OSError:
                        self.skipTest(
                            "Symlink creation unavailable in this environment"
                        )
                with self.assertRaises(FileExistsError):
                    m.rename_no_replace(src, dst)
                self.assert_content("source.mp4", b"source")
                if kind == "file":
                    self.assert_content("occupied.mp4", b"destination")
                else:
                    self.assertTrue(dst.is_symlink())
                dst.unlink()

    def test_existing_temp_even_excluded_extension_stops_before_changes(self):
        self.make("hello.mp4")
        self.make("unrelated_temp.bin", b"recovery")
        self.assertEqual(m.main(), 3)
        self.assert_content("hello.mp4")
        self.assert_content("unrelated_temp.bin", b"recovery")
        self.assertFalse(any(r["event"] == "START" for r in self.records()))

    def test_first_stage_failure_retains_original(self):
        self.make("hello.mp4")
        rename, calls = self.fault({1})
        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 1)
        self.assert_content("hello.mp4")
        self.assertEqual(len(calls), 1)
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_second_stage_failure_recovers_original(self):
        self.make("hello.mp4")
        rename, calls = self.fault({2})
        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 1)
        self.assert_content("hello.mp4")
        self.assertFalse((self.media / "hello_temp.mp4").exists())
        self.assertEqual(len(calls), 3)
        self.assertTrue(any(r["event"] == "RECOVERED" for r in self.records()))

    def test_recovery_failure_retains_temp_and_stops(self):
        self.make("hello.mp4")
        self.make("zebra.mp4")
        rename, _calls = self.fault({2, 3})
        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 3)
        self.assert_content("hello_temp.mp4")
        self.assert_content("zebra.mp4")
        self.assertTrue(
            any(
                r["event"] == "RECOVERY_ERROR"
                and r["current"] == str(self.media / "hello_temp.mp4")
                for r in self.records()
            )
        )

    def test_second_stage_eperm_retries_bounded_then_success(self):
        self.make("hello.mp4")
        rename, calls = self.fault({2, 3}, errno.EPERM)
        with (
            patch.object(m, "rename_no_replace", rename),
            patch.object(m.time, "sleep") as sleep,
        ):
            self.assertEqual(m.main(), 0)
        self.assert_content("Hello.mp4")
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [0.1, 0.3])
        self.assertEqual(sum(r["event"] == "RETRY" for r in self.records()), 2)
        self.assertEqual(len(calls), 4)

    def test_persistent_eperm_is_error_and_recovers(self):
        self.make("hello.mp4")
        rename, calls = self.fault({2, 3, 4}, errno.EPERM)
        with (
            patch.object(m, "rename_no_replace", rename),
            patch.object(m.time, "sleep"),
        ):
            self.assertEqual(m.main(), 1)
        self.assert_content("hello.mp4")
        self.assertEqual(len(calls), 5)
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_eacces_not_retried(self):
        self.make("hello.mp4")
        rename, _calls = self.fault({2}, errno.EACCES)
        with (
            patch.object(m, "rename_no_replace", rename),
            patch.object(m.time, "sleep") as sleep,
        ):
            self.assertEqual(m.main(), 1)
        sleep.assert_not_called()
        self.assert_content("hello.mp4")

    def test_recoverable_middle_error_continues(self):
        for p in self.media.iterdir():
            p.unlink()
        for name in ("alpha.mp4", "middle.mp4", "zebra.mp4"):
            self.make(name)

        def rename(src, dst):
            if src.name == "middle_temp.mp4" and dst.name == "Middle.mp4":
                raise OSError(errno.EIO, "injected middle error")
            self.real_rename(src, dst)

        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 1)
        self.assert_content("Alpha.mp4")
        self.assert_content("middle.mp4")
        self.assert_content("Zebra.mp4")
        successes = [r for r in self.records() if r["event"] == "RENAMED"]
        self.assertEqual(len(successes), 2)
        self.assertEqual(self.records()[-1]["renamed"], len(successes))
        self.assertEqual(self.records()[-1]["not_processed"], 0)
        for record in successes:
            self.assertTrue(Path(record["target"]).is_file())
            self.assertTrue(Path(record["target"]).is_absolute())

    def test_abrupt_interruption_real_subprocess_then_detect_leftover(self):
        self.make("alpha.mp4")
        self.make("middle.mp4")
        code = """import importlib.util, os, pathlib, sys
spec=importlib.util.spec_from_file_location('child',sys.argv[1])
m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
m.FOLDER_PATH=pathlib.Path(sys.argv[2]); m.LOG_DIR=pathlib.Path(sys.argv[3]); m.RULES_DIR=pathlib.Path(sys.argv[4])
m.PATTERN='{process}'; m.DRY_RUN=False
real=m.rename_no_replace
def rename(src,dst):
    real(src,dst)
    if src.name=='middle.mp4': os._exit(77)
m.rename_no_replace=rename
m.main()
"""
        child = subprocess.run(
            [
                sys.executable,
                "-c",
                code,
                str(ROOT / "versatile_title_case_formatter.py"),
                str(self.media),
                str(self.logs),
                str(self.rules),
            ],
            check=False,
            capture_output=True,
        )
        self.assertEqual(child.returncode, 77, child.stderr)
        self.assert_content("Alpha.mp4")
        self.assert_content("middle_temp.mp4")
        records = self.records()
        self.assertEqual(sum(r["event"] == "RENAMED" for r in records), 1)
        self.assertEqual(
            [r["original"] for r in records if r["event"] == "START"][-1],
            str(self.media / "middle.mp4"),
        )
        self.assertEqual(m.main(), 3)
        self.assert_content("middle_temp.mp4")

    def test_dry_run_no_media_mutation_and_no_success(self):
        self.make("hello.mp4")
        self.make("Already Correct.mp4")
        before = {
            p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.media.iterdir()
        }
        with (
            patch.object(m, "DRY_RUN", True),
            patch.object(
                m, "rename_no_replace", side_effect=AssertionError("mutation")
            ),
        ):
            self.assertEqual(m.main(), 0)
        self.assertEqual(
            before,
            {
                p.name: (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.media.iterdir()
            },
        )
        self.assertFalse(
            any(r["event"] in ("START", "RENAMED") for r in self.records())
        )
        self.assertTrue(any(r["event"] == "PLAN" for r in self.records()))

    def test_destination_race_after_check_preserves_both_payloads(self):
        self.make("hello.mp4")

        def rename(src, dst):
            if dst.name == "Hello.mp4":
                dst.write_bytes(b"concurrent destination")
            self.real_rename(src, dst)

        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 3)
        self.assert_content("hello_temp.mp4")
        self.assert_content("Hello.mp4", b"concurrent destination")

    def test_recovery_destination_race_does_not_overwrite(self):
        self.make("hello.mp4")
        count = 0

        def rename(src, dst):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError(errno.EIO, "second stage")
            if count == 3:
                dst.write_bytes(b"concurrent recovery destination")
            self.real_rename(src, dst)

        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 3)
        self.assert_content("hello_temp.mp4")
        self.assert_content("hello.mp4", b"concurrent recovery destination")

    def test_scan_errors_not_treated_as_absence(self):
        with patch.object(
            m.os, "scandir", side_effect=PermissionError(errno.EACCES, "scan denied")
        ):
            with self.assertRaises(PermissionError):
                m.exact_name_exists(self.media / "anything")
            with self.assertRaises(PermissionError):
                m.casefold_name_exists(self.media / "anything")

    def test_logging_failure_stops(self):
        self.make("alpha.mp4")
        self.make("zebra.mp4")
        original = m.os.fsync
        count = 0

        def fsync(fd):
            nonlocal count
            count += 1
            if count == 4:
                raise OSError(errno.ENOSPC, "injected log full")
            original(fd)

        with patch.object(m.os, "fsync", fsync):
            self.assertEqual(m.main(), 3)
        self.assert_content("alpha_temp.mp4")
        self.assert_content("zebra.mp4")
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_unexpected_programming_error_is_not_swallowed(self):
        self.make("hello.mp4")
        with (
            patch.object(
                m, "rename_no_replace", side_effect=TypeError("programming defect")
            ),
            self.assertRaises(TypeError),
        ):
            m.main()
        self.assert_content("hello.mp4")

    def test_unexpected_value_error_propagates_but_invalid_config_returns_two(self):
        self.make("hello.mp4")
        with (
            patch.object(
                m, "rename_no_replace", side_effect=ValueError("programming defect")
            ),
            self.assertRaises(ValueError),
        ):
            m.main()
        with patch.object(m, "LANGUAGE", "invalid"):
            self.assertEqual(m.main(), 2)
        self.assert_content("hello.mp4")

    def test_post_move_error_retains_verified_target_without_success(self):
        self.make("hello.mp4")

        def rename(src, dst):
            self.real_rename(src, dst)
            if dst.name == "Hello.mp4":
                raise OSError(errno.EIO, "reported after move")

        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 1)
        self.assert_content("Hello.mp4")
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_identity_change_or_disappearing_file_is_critical(self):
        self.make("hello.mp4")

        def rename(src, dst):
            self.real_rename(src, dst)
            dst.write_bytes(b"changed by another process")

        with patch.object(m, "rename_no_replace", rename):
            self.assertEqual(m.main(), 3)
        self.assert_content("hello_temp.mp4", b"changed by another process")
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_windows_path_equality_simulation_does_not_skip_case_change(self):
        from pathlib import PureWindowsPath

        self.make("hello.mp4")
        source = PureWindowsPath("C:/synthetic/hello.mp4")
        target = source.with_name("Hello.mp4")
        self.assertEqual(source, target)  # Actual Windows path equality semantics.
        identity, exact, folded = (
            m.file_identity,
            m.exact_name_exists,
            m.casefold_name_exists,
        )
        with (
            patch.object(m, "file_identity", lambda p: identity(self.media / p.name)),
            patch.object(m, "exact_name_exists", lambda p: exact(self.media / p.name)),
            patch.object(
                m,
                "casefold_name_exists",
                lambda p, **kw: folded(self.media / p.name, **kw),
            ),
            patch.object(
                m,
                "rename_no_replace",
                lambda src, dst: self.real_rename(
                    self.media / src.name, self.media / dst.name
                ),
            ),
        ):
            m.apply_case_format_safely(source, target)
        self.assert_content("Hello.mp4")
        self.assertFalse(m.exact_name_exists(self.media / "hello.mp4"))

    @unittest.skipUnless(
        sys.platform.startswith(("linux", "android")), "Linux native backend only"
    )
    def test_missing_native_support_preserves_original(self):
        self.make("hello.mp4")
        with patch.object(m.ctypes, "CDLL", return_value=object()):
            self.assertEqual(m.main(), 1)
        self.assert_content("hello.mp4")
        self.assertFalse(any(r["event"] == "RENAMED" for r in self.records()))

    def test_success_log_sync_failure_preserves_target_and_stops(self):
        self.make("alpha.mp4")
        self.make("zebra.mp4")
        real_write = m.ExecutionLog.write

        def write(log, status, message="", **fields):
            if status == "RENAMED":
                with patch.object(
                    m.os, "fsync", side_effect=OSError(errno.ENOSPC, "sync failed")
                ):
                    real_write(log, status, message, **fields)
            else:
                real_write(log, status, message, **fields)

        with patch.object(m.ExecutionLog, "write", write):
            self.assertEqual(m.main(), 3)
        self.assert_content("Alpha.mp4")
        self.assert_content("zebra.mp4")
        self.assertFalse((self.media / "alpha_temp.mp4").exists())

    def test_first_stage_eperm_not_retried(self):
        self.make("hello.mp4")
        rename, calls = self.fault({1}, errno.EPERM)
        with (
            patch.object(m, "rename_no_replace", rename),
            patch.object(m.time, "sleep") as sleep,
        ):
            self.assertEqual(m.main(), 1)
        self.assert_content("hello.mp4")
        sleep.assert_not_called()
        self.assertEqual(len(calls), 1)

    def test_missing_source_is_critical(self):
        self.make("hello.mp4")
        self.make("zebra.mp4")
        real_apply = m.apply_case_format_safely

        def apply(source, target, emit):
            source.unlink()  # Simulate an external process deleting the file.
            return real_apply(source, target, emit)

        with patch.object(m, "apply_case_format_safely", apply):
            self.assertEqual(m.main(), 3)
        self.assert_content("zebra.mp4")

    @unittest.skipIf(os.name == "nt", "Windows forbids newline characters in filenames")
    def test_unicode_and_newline_names_are_unambiguous_json(self):
        self.make("élan\nand the end.mp4")
        self.assertEqual(m.main(), 0)
        self.assert_content("Élan\nand the End.mp4")
        success = next(r for r in self.records() if r["event"] == "RENAMED")
        self.assertEqual(success["original"], str(self.media / "élan\nand the end.mp4"))
        self.assertEqual(success["current"], success["target"])

    def test_case_sensitive_filesystem_two_distinct_names_are_conflict(self):
        if not self.case_sensitive:
            self.skipTest("Needs distinct case-variant siblings")
        self.make("hello.mp4", b"one")
        self.make("HELLO.mp4", b"two")
        self.assertEqual(m.main(), 3)
        self.assert_content("hello.mp4", b"one")
        self.assert_content("HELLO.mp4", b"two")

    def test_execution_log_each_event_flushes_and_syncs(self):
        with patch.object(m.os, "fsync", wraps=m.os.fsync) as fsync:
            log = m.ExecutionLog()
            log.write("START", original="one", target="two")
            self.assertEqual(json.loads(log.path.read_text())["event"], "START")
            self.assertEqual(fsync.call_count, 1)
            log.write("ERROR", error="synthetic")
            self.assertEqual(len(log.path.read_text().splitlines()), 2)
            self.assertEqual(fsync.call_count, 2)
            log.close()


if __name__ == "__main__":
    unittest.main()
