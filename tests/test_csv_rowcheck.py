"""Tests for csv-rowcheck, using only Python's standard library."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import csv_rowcheck


class CheckCSVTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "input.csv"

    def write(self, content: str) -> None:
        self.path.write_text(content, encoding="utf-8", newline="")

    def test_valid_csv_with_quoted_comma_and_crlf(self) -> None:
        self.path.write_bytes(b'name,note\r\nAda,"hello, world"\r\n')
        self.assertEqual(csv_rowcheck.check_csv(self.path), [])

    def test_duplicate_and_blank_headers_are_reported(self) -> None:
        self.write("id,,id,   \n1,x,1,y\n")
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual([issue.line for issue in issues], [1, 1, 1])
        self.assertEqual(
            [issue.message for issue in issues],
            [
                "blank header name in column 2",
                "duplicate header 'id' in column 3 (first seen in column 1)",
                "blank header name in column 4",
            ],
        )

    def test_duplicate_matching_is_exact_and_case_sensitive(self) -> None:
        self.write("ID,id,ID\n1,2,3\n")
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].message, "duplicate header 'ID' in column 3 (first seen in column 1)")

    def test_width_errors_use_record_start_lines(self) -> None:
        self.write("a,b,c\n1,2\n1,2,3,4\n")
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual([(issue.line, issue.message) for issue in issues], [
            (2, "row has 2 fields; expected 3"),
            (3, "row has 4 fields; expected 3"),
        ])

    def test_quoted_multiline_record_is_parsed_as_one_record(self) -> None:
        self.write('id,note\n1,"first line\nsecond line"\n2,done\n')
        self.assertEqual(csv_rowcheck.check_csv(self.path), [])

    def test_width_issue_after_multiline_record_has_correct_line(self) -> None:
        self.write('id,note\n1,"first line\nsecond line"\n2\n')
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual([(issue.line, issue.message) for issue in issues], [
            (4, "row has 1 fields; expected 2"),
        ])

    def test_header_itself_can_be_quoted_and_multiline(self) -> None:
        self.write('"first\nname",second\n1,2\n')
        self.assertEqual(csv_rowcheck.check_csv(self.path), [])

    def test_utf8_bom_is_accepted(self) -> None:
        self.path.write_bytes(b"\xef\xbb\xbfa,b\n1,2\n")
        self.assertEqual(csv_rowcheck.check_csv(self.path), [])

    def test_empty_file_reports_missing_header(self) -> None:
        self.write("")
        self.assertEqual(
            csv_rowcheck.check_csv(self.path),
            [csv_rowcheck.Issue(1, "missing header row")],
        )

    def test_zero_field_header_and_blank_records_report_width(self) -> None:
        self.write("\nvalue\n")
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual([(issue.line, issue.message) for issue in issues], [
            (1, "header has no columns"),
            (2, "row has 1 fields; expected 0"),
        ])

    def test_blank_record_in_data_is_a_zero_width_record(self) -> None:
        self.write("a,b\n\n1,2\n")
        self.assertEqual(
            csv_rowcheck.check_csv(self.path),
            [csv_rowcheck.Issue(2, "row has 0 fields; expected 2")],
        )

    def test_malformed_quoted_csv_has_line_number(self) -> None:
        self.write('a,b\n1,"unterminated\n')
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].line, 2)
        self.assertTrue(issues[0].message.startswith("invalid CSV:"))

    def test_missing_file_is_reported_instead_of_raising(self) -> None:
        issues = csv_rowcheck.check_csv(self.path)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].line, 1)
        self.assertTrue(issues[0].message.startswith("cannot read CSV:"))

    def test_checking_does_not_modify_file(self) -> None:
        self.write("a,a\n1\n")
        before = self.path.read_bytes()
        csv_rowcheck.check_csv(self.path)
        self.assertEqual(self.path.read_bytes(), before)


class CLITests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "cli.csv"

    def test_cli_success_exit_code_and_output(self) -> None:
        self.path.write_text("a,b\n1,2\n", encoding="utf-8")
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = csv_rowcheck.main([str(self.path)])
        self.assertEqual(result, 0)
        self.assertIn("OK", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_cli_issue_exits_nonzero_and_reports_path_line(self) -> None:
        self.path.write_text("a,b\n1\n", encoding="utf-8")
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = csv_rowcheck.main([str(self.path)])
        self.assertEqual(result, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn(f"{self.path}:2: row has 1 fields; expected 2", stderr.getvalue())

    def test_installed_entry_point_module_invocation(self) -> None:
        self.path.write_text("a\n1\n", encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        process = __import__("subprocess").run(
            [sys.executable, str(Path(csv_rowcheck.__file__)), str(self.path)],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("OK", process.stdout)


if __name__ == "__main__":
    unittest.main()
