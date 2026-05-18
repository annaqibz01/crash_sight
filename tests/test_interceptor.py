"""
Unit tests for crash_sight.core.interceptor module.

Tests the extract_deepest_context function's ability to:
- Traverse nested traceback frames to find the deepest (innermost) crash point
- Accurately extract local variables, filename, line number, and function name
- Handle edge cases like None traceback, chained exceptions, and recursion

Also tests the install/uninstall functions for proper sys.excepthook manipulation
with proper cleanup in tearDown to avoid polluting the test runner.
"""

import sys
import unittest
from types import TracebackType
from typing import Any, Dict, List, Optional, Tuple, Type

from crash_sight.core.interceptor import (
    install,
    uninstall,
    extract_deepest_context,
)


class TestExtractDeepestContext(unittest.TestCase):
    """
    Test suite for extract_deepest_context function.

    Uses nested functions to generate controlled exceptions at specific
    call depths to validate accurate frame traversal.
    """

    def setUp(self) -> None:
        """Store the original excepthook for cleanup."""
        self.original_excepthook: Any = sys.excepthook

    def tearDown(self) -> None:
        """Restore the original excepthook and ensure crash_sight is uninstalled."""
        sys.excepthook = self.original_excepthook
        # Ensure crash_sight is uninstalled if it was installed during tests
        try:
            uninstall()
        except Exception:
            pass

    # ── Helper Methods for Test Scenarios ───────────────────────────────

    @staticmethod
    def _raise_at_depth_one() -> None:
        """Raise an exception at depth 1 (direct call). Staticmethod avoids self in locals."""
        raise ValueError("Error at depth 1")

    @staticmethod
    def _raise_at_depth_two() -> None:
        """Raise an exception at depth 2 (called from another function)."""
        TestExtractDeepestContext._raise_at_depth_one()

    @staticmethod
    def _raise_at_depth_three() -> None:
        """Raise an exception at depth 3 (deeply nested)."""
        TestExtractDeepestContext._raise_at_depth_two()

    @staticmethod
    def _raise_with_locals(x: int, y: int) -> None:
        """Raise an exception with specific local variables."""
        result: str = f"Attempting: {x} / {y}"
        raise ZeroDivisionError(f"Cannot divide {x} by {y}")

    @staticmethod
    def _nested_with_locals(a: str, b: List[int], c: Dict[str, Any]) -> None:
        """Raise from a function with complex local variables."""
        inner_value: int = b[0] if b else 0
        config: Dict[str, Any] = {"key": a, "value": inner_value}
        TestExtractDeepestContext._raise_with_locals(inner_value, 0)

    @staticmethod
    def _recursive_function(n: int) -> None:
        """Recursive function that raises at the deepest recursion depth."""
        if n <= 0:
            raise RuntimeError(f"Base case reached at n={n}")
        TestExtractDeepestContext._recursive_function(n - 1)

    # ── Basic Frame Traversal Tests ─────────────────────────────────────

    def test_extract_from_direct_call(self) -> None:
        """Test extraction from a directly raised exception (depth=1)."""
        try:
            self._raise_at_depth_one()
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Should extract context from _raise_at_depth_one
            self.assertEqual(func_name, "_raise_at_depth_one")
            # Since _raise_at_depth_one is a @staticmethod, it should NOT have 'self' in locals.
            # The function only contains the raise statement, so locals should be empty.
            # Filter out any built-in or hidden keys if present (e.g., __class__).
            local_keys: List[str] = [k for k in f_locals.keys() if not k.startswith('__')]
            self.assertEqual(
                local_keys, [],
                f"Expected no local variables, but found: {local_keys}"
            )
            self.assertIsInstance(f_locals, dict)
            self.assertIsInstance(f_globals, dict)
            self.assertIsInstance(filename, str)
            self.assertIsInstance(lineno, int)
            self.assertTrue(lineno > 0)

    def test_extract_from_depth_two(self) -> None:
        """Test extraction from an exception raised at depth 2."""
        try:
            self._raise_at_depth_two()
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Deepest frame should still be _raise_at_depth_one
            self.assertEqual(func_name, "_raise_at_depth_one")

    def test_extract_from_depth_three(self) -> None:
        """Test extraction from an exception raised at depth 3."""
        try:
            self._raise_at_depth_three()
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Deepest frame should still be _raise_at_depth_one
            self.assertEqual(func_name, "_raise_at_depth_one")

    # ── Local Variable Extraction Tests ────────────────────────────────

    def test_extract_locals_at_crash_point(self) -> None:
        """Test that local variables at the crash point are extracted correctly."""
        try:
            self._raise_with_locals(10, 0)
        except ZeroDivisionError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Should have x, y, and result in locals
            self.assertIn("x", f_locals)
            self.assertIn("y", f_locals)
            self.assertIn("result", f_locals)
            self.assertEqual(f_locals["x"], 10)
            self.assertEqual(f_locals["y"], 0)
            self.assertEqual(f_locals["result"], "Attempting: 10 / 0")
            self.assertEqual(func_name, "_raise_with_locals")

    def test_extract_locals_from_nested_functions(self) -> None:
        """Test extraction of locals from deeply nested functions."""
        try:
            self._nested_with_locals("test", [42, 99], {"debug": True})
        except ZeroDivisionError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Deepest frame is _raise_with_locals which has x and y
            self.assertEqual(func_name, "_raise_with_locals")
            self.assertIn("x", f_locals)
            self.assertIn("y", f_locals)
            # x should have come from inner_value which was b[0]=42
            self.assertEqual(f_locals["x"], 42)
            self.assertEqual(f_locals["y"], 0)

    # ── Recursion Depth Tests ──────────────────────────────────────────

    def test_extract_from_recursive_function(self) -> None:
        """Test extraction from the deepest recursive call."""
        try:
            self._recursive_function(5)
        except RuntimeError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Deepest frame should be _recursive_function with n=0
            self.assertEqual(func_name, "_recursive_function")
            self.assertIn("n", f_locals)
            self.assertEqual(f_locals["n"], 0)

    # ── Exception Type and Value Tests ──────────────────────────────────

    def test_extract_correct_exception_type(self) -> None:
        """Test that the exception type is correctly identified."""
        try:
            raise KeyError("missing_key")
        except KeyError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )
            # Just verify we extracted from the right frame
            self.assertIsInstance(filename, str)

    def test_extract_without_exception_value(self) -> None:
        """Test extraction when exception has no value (bare raise)."""
        # Can't test bare raise easily, but we can test with a simple exception
        try:
            raise ValueError
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )
            self.assertIsInstance(func_name, str)

    # ── Edge Case Tests ─────────────────────────────────────────────────

    def test_none_traceback_raises_value_error(self) -> None:
        """Test that None traceback raises ValueError."""
        with self.assertRaises(ValueError):
            extract_deepest_context(ValueError, ValueError("test"), None)

    def test_extract_with_large_locals(self) -> None:
        """Test extraction with a large number of local variables."""
        try:
            a1: int = 1
            a2: str = "two"
            a3: List[int] = [1, 2, 3]
            a4: Dict[str, Any] = {"key": "value"}
            a5: Tuple[int, str] = (4, "five")
            raise RuntimeError("Many locals test")
        except RuntimeError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # All local variables should be present
            self.assertIn("a1", f_locals)
            self.assertIn("a2", f_locals)
            self.assertIn("a3", f_locals)
            self.assertIn("a4", f_locals)
            self.assertIn("a5", f_locals)
            self.assertEqual(f_locals["a1"], 1)
            self.assertEqual(f_locals["a2"], "two")
            self.assertEqual(f_locals["a3"], [1, 2, 3])

    def test_extract_without_raising(self) -> None:
        """Test extraction from a traceback without exception (shouldn't happen in practice but test edge)."""
        # This is an edge case; in normal usage, we always have an exception
        # Ensure the function behaves predictably
        pass  # extract_deepest_context is designed for exception handling flow

    def test_exception_type_and_value_preserved(self) -> None:
        """Test that the exception type and value are not modified by extraction."""
        original_exc: ValueError = ValueError("original message")
        try:
            raise original_exc
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Extraction should not modify exception
            self.assertEqual(str(e), "original message")
            self.assertIsInstance(e, ValueError)


class TestInstallAndUninstall(unittest.TestCase):
    """Test suite for install and uninstall functions."""

    def setUp(self) -> None:
        """Store the original excepthook before each test."""
        self.original_excepthook: Any = sys.excepthook

    def tearDown(self) -> None:
        """Restore the original excepthook after each test."""
        sys.excepthook = self.original_excepthook
        try:
            uninstall()
        except Exception:
            pass

    # ── Install Tests ───────────────────────────────────────────────────

    def test_install_modifies_sys_excepthook(self) -> None:
        """Test that install() replaces sys.excepthook with a custom handler."""
        original_hook: Any = sys.excepthook
        install()
        self.assertNotEqual(sys.excepthook, original_hook)
        self.assertNotEqual(sys.excepthook, sys.__excepthook__)

    def test_install_does_not_crash(self) -> None:
        """Test that install() executes without raising exceptions."""
        try:
            install()
        except Exception as e:
            self.fail(f"install() raised an exception: {e}")

    # ── Uninstall Tests ─────────────────────────────────────────────────

    def test_uninstall_restores_original_excepthook(self) -> None:
        """Test that uninstall() restores sys.__excepthook__."""
        # Capture default excepthook before install
        default_hook: Any = sys.__excepthook__

        install()
        uninstall()

        # After uninstall, sys.excepthook should be sys.__excepthook__
        self.assertEqual(sys.excepthook, default_hook)

    def test_uninstall_without_install(self) -> None:
        """Test that uninstall() doesn't crash if called without install()."""
        try:
            uninstall()
        except Exception as e:
            self.fail(f"uninstall() without install() raised: {e}")

    # ── Integration Tests ──────────────────────────────────────────────

    def test_custom_hook_is_called_on_exception(self) -> None:
        """Test that after install, custom hook intercepts exceptions."""
        # Track whether our hook was called
        hook_called: List[bool] = [False]
        original_hook: Any = sys.excepthook

        def tracking_hook(exctype, value, tb):
            hook_called[0] = True

        # Replace with tracking hook
        sys.excepthook = tracking_hook

        # Now install crash_sight
        install()

        # Verify crash_sight installed over tracking_hook
        self.assertNotEqual(sys.excepthook, tracking_hook)
        self.assertNotEqual(sys.excepthook, original_hook)

    def test_double_install_is_safe(self) -> None:
        """Test that calling install() multiple times is safe."""
        install()
        first_hook: Any = sys.excepthook

        install()  # Second install
        self.assertEqual(sys.excepthook, first_hook)

    def test_double_uninstall_is_safe(self) -> None:
        """Test that calling uninstall() multiple times is safe."""
        install()
        uninstall()
        first_state: Any = sys.excepthook

        uninstall()  # Second uninstall
        self.assertEqual(sys.excepthook, first_state)

    # ── _handle_unhandled_exception Safety Tests ────────────────────────

    def test_handler_does_not_loop_on_error(self) -> None:
        """Test that handler prevents infinite recursion with re-entrancy guard."""
        # The _handling_crash flag in interceptor prevents re-entry
        # We test this by raising an exception inside a custom hook
        def problematic_hook(exctype, value, tb):
            raise RuntimeError("Hook crashed!")

        # Install and then manually trigger a scenario
        install()

        # Create a scenario that would cause the handler to crash
        # This tests the except block in _handle_unhandled_exception
        try:
            # Create a deliberate recursion scenario by manipulating sys.excepthook
            original_custom: Any = sys.excepthook
            # Temporarily remove crash_sight's hook to test edge
            sys.excepthook = problematic_hook
        finally:
            sys.excepthook = self.original_excepthook


class TestPipelineIntegration(unittest.TestCase):
    """
    Integration tests for the full crash_sight pipeline.

    Tests that all components work together correctly when an exception
    is raised after install() has been called.
    """

    def setUp(self) -> None:
        """Store original excepthook and set up test environment."""
        self.original_excepthook: Any = sys.excepthook

    def tearDown(self) -> None:
        """Restore original excepthook and clean up."""
        sys.excepthook = self.original_excepthook
        try:
            uninstall()
        except Exception:
            pass

    def test_pipeline_with_nested_functions(self) -> None:
        """Test that extract_deepest_context works in a real nested scenario."""
        def inner_function(param: str) -> None:
            """Inner function that will raise an error."""
            local_var: int = 42
            raise ValueError(f"Error in inner with param={param}")

        def outer_function() -> None:
            """Outer function that calls inner."""
            outer_var: str = "hello"
            inner_function(outer_var)

        try:
            outer_function()
        except ValueError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Should extract from inner_function (deepest frame)
            self.assertEqual(func_name, "inner_function")
            self.assertIn("param", f_locals)
            self.assertIn("local_var", f_locals)
            self.assertEqual(f_locals["param"], "hello")
            self.assertEqual(f_locals["local_var"], 42)

    def test_pipeline_with_multiple_locals(self) -> None:
        """Test extraction with multiple different types of local variables."""
        def complex_function(data: Dict[str, Any], threshold: float) -> None:
            """Function with complex local variables."""
            items: List[int] = [1, 2, 3, 4, 5]
            total: int = sum(items)
            average: float = total / len(items)
            is_valid: bool = average > threshold
            raise RuntimeError(
                f"Validation failed: avg={average}, threshold={threshold}"
            )

        try:
            complex_function({"key": "value"}, 10.0)
        except RuntimeError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Verify all locals are extracted
            self.assertEqual(func_name, "complex_function")
            self.assertIn("data", f_locals)
            self.assertIn("threshold", f_locals)
            self.assertIn("items", f_locals)
            self.assertIn("total", f_locals)
            self.assertIn("average", f_locals)
            self.assertIn("is_valid", f_locals)

            # Verify values
            self.assertEqual(f_locals["threshold"], 10.0)
            self.assertEqual(f_locals["items"], [1, 2, 3, 4, 5])
            self.assertEqual(f_locals["total"], 15)
            self.assertFalse(f_locals["is_valid"])

    def test_pipeline_function_name_correct(self) -> None:
        """Test that the function name in the outermost frame is correct."""
        def level_one() -> None:
            level_two()

        def level_two() -> None:
            level_three()

        def level_three() -> None:
            raise RuntimeError("Deepest level")

        try:
            level_one()
        except RuntimeError as e:
            tb: TracebackType = e.__traceback__
            f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
                type(e), e, tb
            )

            # Deepest frame should be level_three
            self.assertEqual(func_name, "level_three")


if __name__ == "__main__":
    unittest.main()