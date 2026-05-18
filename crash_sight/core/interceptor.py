"""
Core Interceptor Engine for crash_sight.

Responsible for hooking into sys.excepthook to intercept unhandled exceptions,
extract post-mortem state, mask sensitive data, display formatted reports,
export Markdown logs, and launch an interactive debugger REPL.

Includes idempotency guard on install() to prevent double-wrapping.
"""

import sys
import traceback
from types import TracebackType
from typing import Any, Dict, Tuple, Type

# Import internal sub-modules
from crash_sight.security.masker import mask_environment
from crash_sight.formatter.terminal import generate_ansi_report
from crash_sight.exporter.markdown import export_to_file
from crash_sight.repl.console import launch_interactive_shell

# Sentinel flag to prevent recursive crash handling
_handling_crash: bool = False

# Sentinel attribute name to detect crash_sight's custom hook
_IDEMPOTENCY_ATTR: str = "_is_crash_sight_installed"


def extract_deepest_context(
    exctype: Type[BaseException],
    value: BaseException,
    tb: TracebackType,
) -> Tuple[Dict[str, Any], Dict[str, Any], str, int, str]:
    """
    Traverse the traceback chain to extract context from the deepest (innermost)
    frame where the exception originated.

    Walks through all traceback frames using `tb.tb_next` until reaching the
    bottom-most frame (where the error actually occurred), then extracts:
    - Local variables (f_locals)
    - Global variables (f_globals)
    - Source filename
    - Line number
    - Function name

    Note: In Python 3.13+ (PEP 667), frame.f_locals returns a FrameLocalsProxy
    object instead of a plain dict. This function explicitly converts both
    f_locals and f_globals to standard dict objects using dict() constructor
    to ensure type compatibility across all Python versions.

    Args:
        exctype: The type of exception that was raised.
        value: The exception instance with its message.
        tb: The traceback object linked to the exception.

    Returns:
        Tuple containing:
        - f_locals (Dict[str, Any]): Local variables at the crash frame.
        - f_globals (Dict[str, Any]): Global variables at the crash frame.
        - filename (str): Path to the source file where error occurred.
        - lineno (int): Line number of the error.
        - function_name (str): Name of the function where error occurred.

    Raises:
        ValueError: If traceback is None or malformed.
    """
    if tb is None:
        raise ValueError("Traceback object cannot be None")

    # Traverse to the deepest frame
    current_tb: TracebackType = tb
    while current_tb.tb_next is not None:
        current_tb = current_tb.tb_next

    # Extract frame information
    frame = current_tb.tb_frame
    # Explicitly convert to dict for compatibility with Python 3.13+ (PEP 667)
    # In Python 3.13+, frame.f_locals returns FrameLocalsProxy, not a plain dict
    f_locals: Dict[str, Any] = dict(frame.f_locals)
    f_globals: Dict[str, Any] = dict(frame.f_globals)
    filename: str = frame.f_code.co_filename
    lineno: int = current_tb.tb_lineno
    function_name: str = frame.f_code.co_name

    return f_locals, f_globals, filename, lineno, function_name


def _safe_format_exception(exctype: Type[BaseException], value: BaseException) -> str:
    """
    Safely extract exception type name and message string.

    Handles edge cases where the exception message might be empty, contain
    unprintable characters, or the exception type is malformed.

    Args:
        exctype: The exception type class.
        value: The exception instance.

    Returns:
        Tuple of (type_name, message_string).
    """
    try:
        exctype_name: str = exctype.__name__
    except Exception:
        exctype_name = "UnknownException"

    try:
        exc_message: str = str(value) if value else ""
    except Exception:
        exc_message = "<error retrieving message>"

    return exctype_name, exc_message


def _handle_unhandled_exception(
    exctype: Type[BaseException],
    value: BaseException,
    tb: TracebackType,
) -> None:
    """
    Internal handler for unhandled exceptions that orchestrates the full
    crash_sight pipeline.

    Pipeline steps:
    1. Extract deepest frame context (locals, globals, location).
    2. Mask sensitive data in extracted variables.
    3. Generate ANSI-colored terminal report.
    4. Print report to stderr.
    5. Export clean Markdown report to file.
    6. Launch interactive REPL for post-mortem debugging.

    This function implements a re-entrancy guard using _handling_crash to
    prevent infinite loops if an exception occurs within the handler itself.

    Args:
        exctype: The type of exception that was raised.
        value: The exception instance with its message.
        tb: The traceback object linked to the exception.
    """
    global _handling_crash

    # Prevent recursive crash handling
    if _handling_crash:
        # Fallback to default excepthook behavior
        sys.__excepthook__(exctype, value, tb)
        return

    _handling_crash = True

    try:
        # Step 1: Extract deepest frame context
        f_locals, f_globals, filename, lineno, func_name = extract_deepest_context(
            exctype, value, tb
        )

        # Step 2: Mask sensitive data
        masked_locals, masked_globals = mask_environment(f_locals, f_globals)

        # Step 3: Format exception info safely
        exctype_name, exc_message = _safe_format_exception(exctype, value)

        # Step 4: Generate ANSI terminal report
        ansi_report: str = generate_ansi_report(
            exctype_name=exctype_name,
            exc_message=exc_message,
            filename=filename,
            lineno=lineno,
            func_name=func_name,
            masked_locals=masked_locals,
        )

        # Step 5: Print report to stderr
        sys.stderr.write(ansi_report)
        sys.stderr.flush()

        # Step 6: Export Markdown report to file
        try:
            markdown_path: str = export_to_file(ansi_report)
            sys.stderr.write(
                f"\033[92m\033[1m✓ Crash report saved to:\033[0m "
                f"\033[96m{markdown_path}\033[0m\n\n"
            )
            sys.stderr.flush()
        except Exception as export_err:
            sys.stderr.write(
                f"\033[93mWarning: Could not export Markdown report: "
                f"{export_err}\033[0m\n"
            )
            sys.stderr.flush()

        # Step 7: Launch interactive post-mortem REPL
        # Merge masked locals and globals for the REPL context
        merged_context: Dict[str, Any] = {}
        merged_context.update(masked_globals)
        merged_context.update(masked_locals)

        try:
            launch_interactive_shell(merged_context)
        except Exception as repl_err:
            sys.stderr.write(
                f"\033[93mWarning: Could not launch REPL: {repl_err}\033[0m\n"
            )
            sys.stderr.flush()

    except Exception as handler_err:
        # If our handler itself crashes, fall back to default excepthook
        # but print a diagnostic first
        sys.stderr.write(
            f"\033[91m\033[1m[crash_sight] Internal error in exception handler:\033[0m\n"
            f"\033[91m{handler_err}\033[0m\n"
        )
        traceback.print_exc()
        sys.__excepthook__(exctype, value, tb)
    finally:
        _handling_crash = False


def install() -> None:
    """
    Install crash_sight's custom exception handler by replacing sys.excepthook.

    After calling this function, all unhandled exceptions in the current Python
    process will be intercepted by crash_sight, which will:
    - Extract detailed context from the crash site.
    - Mask sensitive data for security.
    - Display a formatted ANSI crash report.
    - Export a clean Markdown log file.
    - Launch an interactive post-mortem debugging REPL.

    Idempotency Guard:
    - This function is idempotent: calling install() multiple times is safe.
    - It checks for a sentinel attribute `_is_crash_sight_installed` on the
      current sys.excepthook before replacing it.
    - If the sentinel is present, the function returns immediately without
      modifying sys.excepthook, preventing double-wrapping of hooks.

    Example:
        >>> import crash_sight
        >>> crash_sight.install()
        >>> crash_sight.install()  # Safe: no-op on second call
        >>> # Now any unhandled exception triggers crash_sight's pipeline
    """
    # Idempotency check: if our custom hook is already installed, skip
    current_hook: Any = sys.excepthook
    if hasattr(current_hook, _IDEMPOTENCY_ATTR):
        return

    def _custom_excepthook(
        exctype: Type[BaseException],
        value: BaseException,
        tb: TracebackType,
    ) -> None:
        """
        Custom exception hook that delegates to crash_sight's handler.
        """
        _handle_unhandled_exception(exctype, value, tb)

    # Attach the sentinel attribute to the custom hook function
    setattr(_custom_excepthook, _IDEMPOTENCY_ATTR, True)

    sys.excepthook = _custom_excepthook


def uninstall() -> None:
    """
    Restore the original sys.excepthook behavior.

    Reverts the effect of install() by restoring the default Python exception
    handler. Useful for testing or graceful shutdown scenarios.

    This function is also idempotent: calling uninstall() multiple times is safe.

    Example:
        >>> crash_sight.install()
        >>> # ... run code with crash interception ...
        >>> crash_sight.uninstall()
    """
    sys.excepthook = sys.__excepthook__


__all__ = ["install", "uninstall", "extract_deepest_context"]