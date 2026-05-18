"""
crash_sight - Production-Grade Debugging Engine for Python 3.8+

A zero-dependency post-mortem debugging engine that intercepts unhandled
exceptions to extract precise runtime state, mask sensitive data, display
formatted crash reports, export Markdown logs, and launch interactive
debugging REPLs at the crash point.

Usage:
    >>> import crash_sight
    >>> crash_sight.install()
    >>> # Now any unhandled exception triggers crash_sight's pipeline
"""

from crash_sight.core.interceptor import install, uninstall, extract_deepest_context

__all__ = [
    "install",
    "uninstall",
    "extract_deepest_context",
]

__version__: str = "1.0.0"
__author__: str = "crash_sight Team"
__description__: str = (
    "Zero-dependency Python debugging engine for post-mortem crash analysis "
    "with state extraction, data masking, and interactive REPL."
)