"""
Unit tests for crash_sight.exporter.markdown module.

Tests the export_to_file function's ability to:
- Strip all ANSI escape sequences from reports before writing
- Generate correct timestamped filenames
- Write clean Markdown content to disk
- Handle edge cases like empty reports, special characters, and custom directories
"""

import os
import re
import tempfile
import unittest
from datetime import datetime
from typing import List

from crash_sight.exporter.markdown import export_to_file


class TestExportToFile(unittest.TestCase):
    """Test suite for export_to_file function."""

    def setUp(self) -> None:
        """Create a temporary directory for test outputs."""
        self.test_dir: str = tempfile.mkdtemp()
        self.test_report: str = (
            "\033[91m\033[1m━━━ ⚡ CRASH REPORT ⚡ ━━━\033[0m\n"
            "\033[91m\033[1mZeroDivisionError\033[0m"
            "\033[97m:\033[0m "
            "\033[93mdivision by zero\033[0m\n"
            "\033[92m\033[1m📍 Location:\033[0m\n"
            "  \033[96mFile:\033[0m     /home/user/app.py\n"
            "  \033[96mLine:\033[0m     42\n"
            "  \033[96mFunction:\033[0m calculate()\n"
        )

    def tearDown(self) -> None:
        """Clean up temporary directory and all test files."""
        if os.path.exists(self.test_dir):
            for root, dirs, files in os.walk(self.test_dir, topdown=False):
                for name in files:
                    os.remove(os.path.join(root, name))
                for name in dirs:
                    os.rmdir(os.path.join(root, name))
            os.rmdir(self.test_dir)

    # ── ANSI Code Stripping Tests ────────────────────────────────────────

    def test_strips_all_ansi_codes(self) -> None:
        """Test that all ANSI escape sequences are removed from the output file."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Verify no ANSI escape sequences remain
        self.assertNotIn("\033", content)
        self.assertNotIn("\x1b", content)
        self.assertNotIn("[0m", content)
        self.assertNotIn("[91m", content)
        self.assertNotIn("[92m", content)
        self.assertNotIn("[93m", content)
        self.assertNotIn("[96m", content)
        self.assertNotIn("[97m", content)
        self.assertNotIn("[1m", content)

    def test_strips_consecutive_ansi_codes(self) -> None:
        """Test that consecutive ANSI codes are all stripped."""
        report_with_consecutive: str = (
            "\033[91m\033[1m\033[4mError Text\033[0m"
        )

        filepath: str = export_to_file(report_with_consecutive, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should only contain "Error Text" without any ANSI codes
        self.assertIn("Error Text", content)
        self.assertNotIn("\033", content)

    def test_strips_ansi_from_empty_report(self) -> None:
        """Test stripping ANSI codes from an empty or whitespace-only report."""
        empty_report: str = "\033[0m\n\033[91m  \033[0m\n"

        filepath: str = export_to_file(empty_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should have no ANSI codes, but may have whitespace lines
        self.assertNotIn("\033", content)
        self.assertNotIn("\x1b", content)

    def test_strips_complex_ansi_patterns(self) -> None:
        """Test stripping complex ANSI patterns with background colors."""
        complex_report: str = (
            "\033[41m\033[97m\033[1m ERROR \033[0m"
            "\033[42m\033[30m OK \033[0m"
        )

        filepath: str = export_to_file(complex_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        self.assertIn("ERROR", content)
        self.assertIn("OK", content)
        self.assertNotIn("\033", content)

    # ── Filename Format Tests ────────────────────────────────────────────

    def test_filename_uses_correct_timestamp_format(self) -> None:
        """Test that filename follows the pattern crash_report_YYYYMMDD_HHMMSS.md."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        filename: str = os.path.basename(filepath)

        # Check filename pattern using regex
        pattern: re.Pattern = re.compile(
            r"^crash_report_\d{8}_\d{6}\.md$"
        )
        self.assertTrue(
            pattern.match(filename),
            f"Filename '{filename}' does not match expected pattern"
        )

    def test_filename_uses_current_timestamp(self) -> None:
        """Test that the timestamp in the filename matches current time."""
        # Remove microsecond precision to match filename format (second-level precision)
        before: datetime = datetime.now().replace(microsecond=0)
        filepath: str = export_to_file(self.test_report, self.test_dir)
        # Remove microsecond precision for consistent comparison
        after: datetime = datetime.now().replace(microsecond=0)

        filename: str = os.path.basename(filepath)

        # Extract timestamp from filename
        match: re.Match = re.search(r"_(\d{8})_(\d{6})", filename)
        self.assertIsNotNone(match, "Could not extract timestamp from filename")

        file_date: str = match.group(1)
        file_time: str = match.group(2)

        # Parse the timestamp
        file_timestamp: datetime = datetime.strptime(
            f"{file_date}_{file_time}",
            "%Y%m%d_%H%M%S"
        )

        # Timestamp should be between before and after
        self.assertGreaterEqual(file_timestamp, before)
        self.assertLessEqual(file_timestamp, after)

    def test_filename_ends_with_md_extension(self) -> None:
        """Test that filename ends with .md extension."""
        filepath: str = export_to_file(self.test_report, self.test_dir)
        self.assertTrue(filepath.endswith(".md"))

    # ── File Content Tests ──────────────────────────────────────────────

    def test_file_contains_header(self) -> None:
        """Test that the output file contains a Markdown header."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should have a header with crash report title
        self.assertIn("# 🚨 Crash Report", content)

    def test_file_contains_timestamp(self) -> None:
        """Test that the output file contains a generation timestamp."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should have a timestamp field
        self.assertIn("**Generated:**", content)

    def test_file_contains_clean_report_content(self) -> None:
        """Test that the file contains the report content without ANSI codes."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should contain meaningful content from the report
        self.assertIn("CRASH REPORT", content)
        self.assertIn("ZeroDivisionError", content)
        self.assertIn("division by zero", content)
        self.assertIn("/home/user/app.py", content)

    def test_file_content_is_markdown_formatted(self) -> None:
        """Test that the output is clean Markdown without ANSI artifacts."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Verify no raw ANSI control characters remain
        ansi_pattern: re.Pattern = re.compile(r'\x1b\[[0-9;]*m')
        self.assertEqual(len(ansi_pattern.findall(content)), 0)

    # ── Directory Handling Tests ─────────────────────────────────────────

    def test_custom_destination_directory(self) -> None:
        """Test that file is created in the specified custom directory."""
        custom_dir: str = os.path.join(self.test_dir, "custom_reports")
        filepath: str = export_to_file(self.test_report, custom_dir)

        # File should be inside the custom directory
        self.assertTrue(os.path.dirname(filepath).endswith("custom_reports"))
        self.assertTrue(os.path.exists(filepath))

    def test_default_destination_directory(self) -> None:
        """Test that default destination is current working directory."""
        filepath: str = export_to_file(self.test_report)

        # File should exist (in current directory)
        self.assertTrue(os.path.exists(filepath))

        # Clean up the file created in current directory
        os.remove(filepath)

    def test_non_existent_directory_creates_it(self) -> None:
        """Test that non-existent destination directory is created."""
        new_dir: str = os.path.join(self.test_dir, "new", "nested", "dirs")
        filepath: str = export_to_file(self.test_report, new_dir)

        # Directory should have been created
        self.assertTrue(os.path.exists(new_dir))
        self.assertTrue(os.path.exists(filepath))

    def test_relative_path_directory(self) -> None:
        """Test that relative paths work correctly."""
        original_cwd: str = os.getcwd()
        try:
            os.chdir(self.test_dir)
            relative_dir: str = "relative_reports"
            filepath: str = export_to_file(self.test_report, relative_dir)

            # File should exist at the relative path
            expected_path: str = os.path.join(self.test_dir, relative_dir)
            self.assertTrue(os.path.exists(expected_path))
            self.assertTrue(os.path.exists(filepath))
        finally:
            os.chdir(original_cwd)

    # ── Return Value Tests ───────────────────────────────────────────────

    def test_returns_absolute_path(self) -> None:
        """Test that function returns an absolute file path."""
        filepath: str = export_to_file(self.test_report, self.test_dir)
        self.assertTrue(os.path.isabs(filepath))

    def test_returned_path_points_to_existing_file(self) -> None:
        """Test that the returned path points to an existing file."""
        filepath: str = export_to_file(self.test_report, self.test_dir)
        self.assertTrue(os.path.isfile(filepath))

    # ── Edge Case Tests ──────────────────────────────────────────────────

    def test_empty_report_string(self) -> None:
        """Test with an empty string as the report."""
        filepath: str = export_to_file("", self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Should have at least the header
        self.assertTrue(len(content) > 0)
        self.assertIn("# 🚨 Crash Report", content)

    def test_report_with_only_ansi_codes(self) -> None:
        """Test with a report that is only ANSI codes."""
        ansi_only: str = "\033[91m\033[1m\033[0m"

        filepath: str = export_to_file(ansi_only, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # After stripping ANSI, there should be no visible content
        # but still have the header
        self.assertIn("# 🚨 Crash Report", content)

    def test_report_with_newlines_and_tabs(self) -> None:
        """Test that newlines and tabs are preserved after stripping ANSI."""
        report_with_whitespace: str = (
            "\033[91mLine 1\033[0m\n"
            "\033[92m\tIndented Line\033[0m\n"
            "\033[93m  Spaced Line\033[0m"
        )

        filepath: str = export_to_file(report_with_whitespace, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Whitespace should be preserved
        self.assertIn("Line 1", content)
        self.assertIn("Indented Line", content)
        self.assertIn("Spaced Line", content)

    def test_unicode_characters_in_report(self) -> None:
        """Test that unicode characters are preserved after stripping ANSI."""
        unicode_report: str = (
            "\033[91m⚠️  WARNING: Value too high\033[0m\n"
            "\033[93mTemperatura: 42°C\033[0m\n"
            "\033[96mÜber cool: 100%\033[0m"
        )

        filepath: str = export_to_file(unicode_report, self.test_dir)

        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()

        # Unicode characters should be preserved
        self.assertIn("⚠️", content)
        self.assertIn("°C", content)
        self.assertIn("Über", content)

    def test_consecutive_exports_produce_different_filenames(self) -> None:
        """Test that consecutive exports generate different filenames."""
        filepath1: str = export_to_file(self.test_report, self.test_dir)
        filepath2: str = export_to_file(self.test_report, self.test_dir)

        # Filenames should differ (different timestamps)
        self.assertNotEqual(filepath1, filepath2)

    def test_file_is_writable_and_readable(self) -> None:
        """Test that the exported file is both writable and readable."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        # File should be readable
        with open(filepath, "r", encoding="utf-8") as f:
            content: str = f.read()
        self.assertTrue(len(content) > 0)

    def test_file_size_is_reasonable(self) -> None:
        """Test that the exported file is not excessively large."""
        filepath: str = export_to_file(self.test_report, self.test_dir)

        file_size: int = os.path.getsize(filepath)
        # Should be reasonable size (not >1MB for a single report)
        self.assertLess(file_size, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()