"""
Terminal Formatter for crash_sight.

Generates beautifully formatted ANSI-colored crash reports for CLI output,
extracting code context around the crash line using linecache.
"""

import linecache
from typing import Dict, Any, List

# ANSI escape code definitions
RESET: str = "\033[0m"
RED: str = "\033[91m"
GREEN: str = "\033[92m"
YELLOW: str = "\033[93m"
CYAN: str = "\033[96m"
BOLD: str = "\033[1m"
DIM: str = "\033[2m"
WHITE: str = "\033[97m"
BG_RED: str = "\033[41m"

# Code context window size (lines before and after the error line)
CONTEXT_WINDOW: int = 2


def _extract_code_context(
    filename: str,
    lineno: int,
) -> List[str]:
    """
    Extract a window of source code around the crash line using linecache.

    Args:
        filename: Path to the source file.
        lineno: Line number where the error occurred (1-indexed).

    Returns:
        List of formatted code lines with line numbers.
        Each line is a tuple of (line_number, content, is_error_line).
    """
    context_lines: List[str] = []
    start_line: int = max(1, lineno - CONTEXT_WINDOW)
    end_line: int = lineno + CONTEXT_WINDOW

    for current_line in range(start_line, end_line + 1):
        raw_line: str = (linecache.getline(filename, current_line) or "").rstrip(
            "\n"
        )

        if current_line == lineno:
            # Error line with prominent marker
            formatted_line: str = (
                f"{RED}{BOLD}---> {current_line:4d}{RESET}"
                f"  {BG_RED}{WHITE}{BOLD} {raw_line} {RESET}"
            )
        else:
            # Regular context line
            formatted_line = (
                f"{DIM}     {current_line:4d}{RESET}"
                f"  {raw_line}"
            )

        context_lines.append(formatted_line)

    return context_lines


def _format_locals(masked_locals: Dict[str, Any]) -> str:
    """
    Format the masked local variables dictionary into a readable string.

    Args:
        masked_locals: Dictionary of masked local variables.

    Returns:
        Formatted string representation of variables.
    """
    if not masked_locals:
        return f"  {DIM}(no local variables captured){RESET}\n"

    lines: List[str] = []
    for key, value in masked_locals.items():
        # Truncate long string representations
        repr_value: str = repr(value)
        if len(repr_value) > 200:
            repr_value = repr_value[:197] + "..."

        lines.append(
            f"  {CYAN}{key}{RESET} = {YELLOW}{repr_value}{RESET}"
        )

    return "\n".join(lines) + "\n"


def generate_ansi_report(
    exctype_name: str,
    exc_message: str,
    filename: str,
    lineno: int,
    func_name: str,
    masked_locals: Dict[str, Any],
) -> str:
    """
    Generate a complete ANSI-formatted crash report for terminal output.

    Constructs a detailed, color-coded report including:
    - Exception type and message header
    - Location information (file, line, function)
    - Code context window around the crash line
    - Masked local variables at the crash point

    Args:
        exctype_name: Name of the exception class (e.g., "ValueError").
        exc_message: The exception's error message string.
        filename: Absolute or relative path to the source file.
        lineno: Line number where the exception was raised (1-indexed).
        func_name: Name of the function where the exception occurred.
        masked_locals: Dictionary of local variables with sensitive data masked.

    Returns:
        A complete ANSI-escaped string ready for terminal printing.

    Example:
        >>> report = generate_ansi_report(
        ...     "ZeroDivisionError",
        ...     "division by zero",
        ...     "/home/user/app.py",
        ...     42,
        ...     "calculate",
        ...     {"x": 10, "y": 0}
        ... )
        >>> print(report)
    """
    report_parts: List[str] = []

    # ── Header ──────────────────────────────────────────────────────────────
    report_parts.append(
        f"\n{RED}{BOLD}━━━ ⚡ CRASH REPORT ⚡ ━━━{RESET}\n"
    )

    # Exception type and message
    report_parts.append(
        f"{RED}{BOLD}{exctype_name}{RESET}"
        f"{WHITE}:{RESET} "
        f"{YELLOW}{exc_message}{RESET}\n"
    )

    # ── Location ────────────────────────────────────────────────────────────
    report_parts.append(
        f"{GREEN}{BOLD}📍 Location:{RESET}\n"
        f"  {CYAN}File:{RESET}     {filename}\n"
        f"  {CYAN}Line:{RESET}     {lineno}\n"
        f"  {CYAN}Function:{RESET} {func_name}()\n"
    )

    # ── Code Context ────────────────────────────────────────────────────────
    report_parts.append(
        f"\n{GREEN}{BOLD}📄 Code Context:{RESET}\n"
    )

    context_lines: List[str] = _extract_code_context(filename, lineno)
    report_parts.append("\n".join(context_lines))
    report_parts.append("\n")

    # ── Local Variables ─────────────────────────────────────────────────────
    report_parts.append(
        f"\n{GREEN}{BOLD}🔍 Local Variables (masked):{RESET}\n"
    )
    report_parts.append(_format_locals(masked_locals))

    # ── Footer ──────────────────────────────────────────────────────────────
    report_parts.append(
        f"{DIM}{'─' * 60}{RESET}\n"
    )

    # Join all parts into a single string
    return "".join(report_parts)