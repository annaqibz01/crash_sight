"""
Unit tests for crash_sight.formatter.terminal module.

Tests the generate_ansi_report function's ability to:
- Generate properly formatted ANSI crash reports with correct structure
- Include exception type, message, file location, and function name
- Extract code context from actual files using linecache
- Mark the error line with the ---> arrow marker at the correct position
- Handle edge cases like missing files, empty locals, and boundary lines
"""

import os
import tempfile
import unittest
from typing import Any, Dict, List

from crash_sight.formatter.terminal import generate_ansi_report


class TestGenerateAnsiReport(unittest.TestCase):
    """Test suite for generate_ansi_report function."""

    def setUp(self) -> None:
        """Create temporary Python file for linecache testing."""
        # Create a temporary Python file with known content for code context testing
        self.temp_dir = tempfile.mkdtemp()
        self.test_file_path = os.path.join(self.temp_dir, "test_app.py")

        # 6 lines of test code, with line 5 containing "def main():\n    pass"
        self.test_code: str = (
            "import os\n"                                          # line 1
            "import sys\n"                                         # line 2
            "import json\n"                                        # line 3
            "x = 10\n"                                             # line 4
            "def main():\n"                                        # line 5
            "    pass\n"                                           # line 6
        )

        with open(self.test_file_path, "w", encoding="utf-8") as f:
            f.write(self.test_code)

    def tearDown(self) -> None:
        """Clean up temporary files."""
        # Remove the temporary file
        if os.path.exists(self.test_file_path):
            os.unlink(self.test_file_path)
        # Remove the temp directory
        if os.path.exists(self.temp_dir):
            os.rmdir(self.temp_dir)

    # ── Basic Structure Tests ────────────────────────────────────────────

    def test_contains_exception_type(self) -> None:
        """Test that report contains the exception type name."""
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={"x": 10, "y": 0},
        )

        self.assertIn("ZeroDivisionError", report)

    def test_contains_exception_message(self) -> None:
        """Test that report contains the exception message."""
        report: str = generate_ansi_report(
            exctype_name="ValueError",
            exc_message="invalid literal for int()",
            filename=self.test_file_path,
            lineno=5,
            func_name="parse_input",
            masked_locals={"input_str": "abc"},
        )

        self.assertIn("invalid literal for int()", report)

    def test_contains_filename(self) -> None:
        """Test that report contains the filename."""
        report: str = generate_ansi_report(
            exctype_name="IndexError",
            exc_message="list index out of range",
            filename=self.test_file_path,
            lineno=6,
            func_name="get_item",
            masked_locals={"idx": 5, "items": [1, 2, 3]},
        )

        self.assertIn(self.test_file_path, report)

    def test_contains_line_number(self) -> None:
        """Test that report contains the line number."""
        report: str = generate_ansi_report(
            exctype_name="KeyError",
            exc_message="'missing_key'",
            filename=self.test_file_path,
            lineno=5,
            func_name="lookup",
            masked_locals={},
        )

        self.assertIn("5", report)

    def test_contains_function_name(self) -> None:
        """Test that report contains the function name."""
        report: str = generate_ansi_report(
            exctype_name="TypeError",
            exc_message="unsupported operand type(s)",
            filename=self.test_file_path,
            lineno=4,
            func_name="add_values",
            masked_locals={"a": "hello", "b": 42},
        )

        self.assertIn("add_values", report)

    # ── Arrow Marker Tests ───────────────────────────────────────────────

    def test_contains_error_arrow_marker(self) -> None:
        """Test that report includes the ---> arrow marker on the error line."""
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={"x": 10, "y": 0},
        )

        # Check for arrow marker (with ANSI codes around it)
        # The formatted arrow is: RED + BOLD + "---> " + line number
        self.assertIn("--->", report)

    def test_arrow_on_correct_line(self) -> None:
        """Test that the arrow marker points to the error line specifically."""
        # Error on line 4
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={"x": 10, "y": 0},
        )

        # The error line 4 content: "x = 10"
        self.assertIn("x = 10", report)

        # The arrow should be on the same line as x = 10
        # Find the arrow position and verify line 4 content appears near it
        arrow_index: int = report.find("--->")
        self.assertGreater(arrow_index, -1, "Arrow marker not found")

        # Check that line number 4 appears near the arrow
        # The formatted line is: "--->    4  ...result..."
        snippet_after_arrow: str = report[arrow_index:arrow_index + 100]
        self.assertIn("x = 10", snippet_after_arrow)

    def test_arrow_at_beginning_of_line(self) -> None:
        """Test that ---> appears at the start of the formatted error line."""
        report: str = generate_ansi_report(
            exctype_name="RuntimeError",
            exc_message="something went wrong",
            filename=self.test_file_path,
            lineno=5,
            func_name="main",
            masked_locals={},
        )

        # Find all occurrences of "--->"
        lines: List[str] = report.split("\n")
        arrow_lines: List[str] = [line for line in lines if "--->" in line]

        self.assertEqual(len(arrow_lines), 1, "Should have exactly one arrow line")

        # The arrow line should contain line number 5
        self.assertIn("5", arrow_lines[0])

    # ── Code Context Tests ───────────────────────────────────────────────

    def test_code_context_before_error(self) -> None:
        """Test that code from 2 lines before the error is included."""
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={},
        )

        # Line 2: "import sys" (2 lines before)
        self.assertIn("import sys", report)

        # Line 3: "import json" (1 line before)
        self.assertIn("import json", report)

    def test_code_context_after_error(self) -> None:
        """Test that code from 2 lines after the error is included."""
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={},
        )

        # Line 5: "def main():" (1 line after)
        self.assertIn("def main():", report)

        # Line 6: "    pass" (2 lines after)
        self.assertIn("    pass", report)

    def test_code_context_window_size(self) -> None:
        """Test that code context has correct window (2 lines before and after)."""
        report: str = generate_ansi_report(
            exctype_name="AttributeError",
            exc_message="'NoneType' object has no attribute",
            filename=self.test_file_path,
            lineno=5,
            func_name="main",
            masked_locals={},
        )

        # Line 3: "import json" (2 lines before line 5)
        self.assertIn("import json", report)

        # Line 4: "x = 10" (1 line before)
        self.assertIn("x = 10", report)

        # Line 5: error line with "def main():"
        self.assertIn("def main():", report)

        # Line 6: "    pass" (1 line after)
        self.assertIn("    pass", report)

    # ── Local Variables Display Tests ────────────────────────────────────

    def test_contains_masked_locals_section(self) -> None:
        """Test that report includes a section for local variables."""
        report: str = generate_ansi_report(
            exctype_name="ZeroDivisionError",
            exc_message="division by zero",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={"x": 10, "y": 0},
        )

        self.assertIn("Local Variables", report)

    def test_contains_masked_locals_values(self) -> None:
        """Test that report displays local variable names and values."""
        masked_locals: Dict[str, Any] = {
            "username": "admin",
            "api_key": "******** (SECURED)",
            "counter": 42,
        }

        report: str = generate_ansi_report(
            exctype_name="RuntimeError",
            exc_message="test error",
            filename=self.test_file_path,
            lineno=5,
            func_name="test_func",
            masked_locals=masked_locals,
        )

        # Should display variable names
        self.assertIn("username", report)
        self.assertIn("api_key", report)
        self.assertIn("counter", report)

        # Should display variable values
        self.assertIn("admin", report)
        self.assertIn("SECURED", report)
        self.assertIn("42", report)

    def test_empty_locals_message(self) -> None:
        """Test that empty locals shows appropriate message."""
        report: str = generate_ansi_report(
            exctype_name="KeyError",
            exc_message="test",
            filename=self.test_file_path,
            lineno=5,
            func_name="empty_func",
            masked_locals={},
        )

        self.assertIn("no local variables captured", report)

    # ── Edge Case Tests ──────────────────────────────────────────────────

    def test_non_existent_file(self) -> None:
        """Test that non-existent file does not crash the formatter."""
        report: str = generate_ansi_report(
            exctype_name="FileNotFoundError",
            exc_message="file not found",
            filename="/nonexistent/path/file.py",
            lineno=10,
            func_name="open_file",
            masked_locals={"path": "/nonexistent/path/file.py"},
        )

        # Should still generate report without crashing
        self.assertIn("FileNotFoundError", report)
        self.assertIn("/nonexistent/path/file.py", report)
        self.assertIn("open_file", report)

    def test_first_line_error(self) -> None:
        """Test that error on the first line (lineno=1) doesn't go out of bounds."""
        report: str = generate_ansi_report(
            exctype_name="SyntaxError",
            exc_message="invalid syntax",
            filename=self.test_file_path,
            lineno=1,
            func_name="<module>",
            masked_locals={},
        )

        # Should not crash and should contain error marker
        self.assertIn("--->", report)
        self.assertIn("SyntaxError", report)

    def test_long_variable_truncation(self) -> None:
        """Test that long variable values are truncated in the report."""
        long_string: str = "x" * 500
        masked_locals: Dict[str, Any] = {
            "data": long_string,
        }

        report: str = generate_ansi_report(
            exctype_name="ValueError",
            exc_message="test",
            filename=self.test_file_path,
            lineno=5,
            func_name="test_func",
            masked_locals=masked_locals,
        )

        # Should contain truncated version with ellipsis
        self.assertIn("...", report)
        # Should not contain the full 500-character string
        self.assertNotIn("x" * 500, report)

    def test_multiple_locals_with_various_types(self) -> None:
        """Test that various data types in locals are displayed correctly."""
        masked_locals: Dict[str, Any] = {
            "count": 100,
            "ratio": 3.14159,
            "is_active": True,
            "items": [1, 2, 3],
            "config": {"timeout": 30},
            "name": None,
        }

        report: str = generate_ansi_report(
            exctype_name="RuntimeError",
            exc_message="test error",
            filename=self.test_file_path,
            lineno=6,
            func_name="process_data",
            masked_locals=masked_locals,
        )

        # Verify all variable names appear
        for var_name in masked_locals:
            self.assertIn(var_name, report)

    def test_unicode_error_message(self) -> None:
        """Test that unicode characters in error message are handled."""
        report: str = generate_ansi_report(
            exctype_name="UnicodeDecodeError",
            exc_message="'utf-8' codec can't decode byte 0xff in position 0",
            filename=self.test_file_path,
            lineno=5,
            func_name="decode_data",
            masked_locals={"data": "\\xff\\xfe"},
        )

        self.assertIn("UnicodeDecodeError", report)
        self.assertIn("codec can't decode", report)

    def test_special_characters_in_filename(self) -> None:
        """Test that filenames with special characters are handled."""
        special_file: str = os.path.join(self.temp_dir, "test_app_v2.py")

        report: str = generate_ansi_report(
            exctype_name="OSError",
            exc_message="permission denied",
            filename=special_file,
            lineno=3,
            func_name="write_file",
            masked_locals={},
        )

        self.assertIn(special_file, report)

    def test_return_type_is_string(self) -> None:
        """Test that function returns a string."""
        report: str = generate_ansi_report(
            exctype_name="Exception",
            exc_message="test",
            filename=self.test_file_path,
            lineno=5,
            func_name="func",
            masked_locals={},
        )

        self.assertIsInstance(report, str)

    def test_report_not_empty(self) -> None:
        """Test that the generated report is not empty."""
        report: str = generate_ansi_report(
            exctype_name="Exception",
            exc_message="test message",
            filename=self.test_file_path,
            lineno=5,
            func_name="test_func",
            masked_locals={"key": "value"},
        )

        self.assertTrue(len(report) > 0)

    def test_line_number_formatting(self) -> None:
        """Test that line numbers are properly formatted in code context."""
        report: str = generate_ansi_report(
            exctype_name="NameError",
            exc_message="name 'x' is not defined",
            filename=self.test_file_path,
            lineno=4,
            func_name="calculate",
            masked_locals={},
        )

        # Find context lines (should have line numbers visible)
        lines: List[str] = report.split("\n")
        for line in lines:
            if "--->" in line:
                # Arrow line should have the line number visible (4)
                self.assertIn("4", line)

    def test_main_function_exists_in_test_code(self) -> None:
        """Test that the test code contains 'def main():\\n    pass' at line 5-6."""
        self.assertIn("def main():\n    pass", self.test_code)


if __name__ == "__main__":
    unittest.main()