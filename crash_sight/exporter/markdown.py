"""
Markdown Exporter Engine for crash_sight.

Converts ANSI-colored terminal crash reports into clean Markdown files
for documentation, logging, or CI/CD pipeline consumption.
"""

import os
import re
from datetime import datetime
from typing import Optional

# Regex pattern to remove ANSI escape sequences
# Matches sequences like \033[0m, \033[91m, \033[1m, etc.
ANSI_ESCAPE_PATTERN: re.Pattern = re.compile(r'\x1b\[[0-9;]*m')

# Filename timestamp format
TIMESTAMP_FORMAT: str = "%Y%m%d_%H%M%S"

# Default output directory
DEFAULT_DIR: str = "."


def _strip_ansi_codes(text: str) -> str:
    """
    Remove all ANSI escape sequences from a string.

    Args:
        text: Input string containing ANSI color codes.

    Returns:
        Clean string with all ANSI sequences removed.
    """
    return ANSI_ESCAPE_PATTERN.sub('', text)


def _generate_filename(counter: int = 0) -> str:
    """
    Generate a timestamped filename for the crash report.

    Uses the current system time to create a unique filename
    following the pattern: crash_report_YYYYMMDD_HHMMSS.md

    If a counter is provided (counter > 0), appends _N suffix to
    avoid filename collisions when multiple reports are generated
    within the same second.

    Args:
        counter: Optional numeric suffix counter to avoid collisions.
                0 means no suffix. 1 means _1, 2 means _2, etc.

    Returns:
        Filename string with timestamp and optional counter suffix.
    """
    timestamp: str = datetime.now().strftime(TIMESTAMP_FORMAT)
    
    if counter > 0:
        return f"crash_report_{timestamp}_{counter}.md"
    else:
        return f"crash_report_{timestamp}.md"


def _build_header() -> str:
    """
    Build the Markdown header and metadata section for the report.

    Returns:
        Markdown-formatted header string.
    """
    now: datetime = datetime.now()
    timestamp_str: str = now.strftime("%Y-%m-%d %H:%M:%S")

    header: str = (
        "# 🚨 Crash Report\n\n"
        f"**Generated:** {timestamp_str}\n\n"
        "---\n\n"
    )
    return header


def export_to_file(
    ansi_report: str,
    destination_dir: str = ".",
) -> str:
    """
    Export a cleaned ANSI crash report to a Markdown file.

    Processes the ANSI-colored report by:
    1. Stripping all ANSI escape sequences for clean Markdown formatting.
    2. Prepending a header with generation timestamp.
    3. Writing to a timestamped file in the specified directory.

    Race Condition Handling:
    - If multiple exports occur within the same second, the function
      automatically appends a numeric counter suffix (_1, _2, etc.)
      to ensure unique filenames and prevent file overwrites.
    - The counter loop checks for existing files before writing.

    Args:
        ansi_report: The full ANSI-escaped crash report string from
                     the terminal formatter.
        destination_dir: Directory path where the report file will be saved.
                        Defaults to current working directory (".").

    Returns:
        Absolute path to the generated Markdown report file.

    Raises:
        OSError: If the destination directory does not exist or is not writable.

    Example:
        >>> report = generate_ansi_report(...)  # From terminal formatter
        >>> filepath = export_to_file(report, "./crash_reports")
        >>> print(f"Report saved to: {filepath}")
        Report saved to: /home/user/crash_reports/crash_report_20231201_143022.md
    """
    # Resolve destination directory
    dest_dir: str = os.path.abspath(destination_dir) if destination_dir else os.path.abspath(DEFAULT_DIR)

    # Ensure destination directory exists
    os.makedirs(dest_dir, exist_ok=True)

    # Strip ANSI codes from the report
    clean_report: str = _strip_ansi_codes(ansi_report)

    # Build complete Markdown content
    header: str = _build_header()
    markdown_content: str = header + clean_report

    # Generate unique filename with collision avoidance
    # Loop to handle race conditions when multiple exports happen in the same second
    counter: int = 0
    while True:
        filename: str = _generate_filename(counter)
        full_path: str = os.path.join(dest_dir, filename)
        
        # Check if file already exists
        if not os.path.exists(full_path):
            break
        
        # Increment counter to try next suffix
        counter += 1
        
        # Safety limit to prevent infinite loops (unlikely but possible)
        if counter > 1000:
            # Fallback: use millisecond precision timestamp
            fallback_timestamp: str = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
            filename = f"crash_report_{fallback_timestamp}.md"
            full_path = os.path.join(dest_dir, filename)
            break

    # Write to file
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)

    return os.path.abspath(full_path)


__all__ = ["export_to_file"]