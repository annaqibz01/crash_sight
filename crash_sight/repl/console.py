"""
Post-Mortem REPL Console for crash_sight.

Launches an interactive Python console session at the exact memory state
where the application crashed, with all context variables pre-loaded
and sensitive data masked for security.
"""

import code
import sys
from typing import Dict, Any

# ANSI color codes for banner styling
RESET: str = "\033[0m"
RED: str = "\033[91m"
GREEN: str = "\033[92m"
YELLOW: str = "\033[93m"
CYAN: str = "\033[96m"
BOLD: str = "\033[1m"
DIM: str = "\033[2m"
WHITE: str = "\033[97m"
BG_RED: str = "\033[41m"
BG_GREEN: str = "\033[42m"


def _build_banner(eof_shortcut: str = "Ctrl+D") -> str:
    """
    Build an informative and aesthetic CLI banner for the post-mortem REPL.

    The banner displays crash_sight branding, instructions for the developer,
    and visual separators for clarity.

    Returns:
        ANSI-colored banner string.
    """
    banner: str = (
        f"\n"
        f"{RED}{BOLD}━━━ ⚡ CRASH_SIGHT POST-MORTEM REPL ⚡ ━━━{RESET}\n"
        f"\n"
        f"{YELLOW}{BOLD}🔍 You are now in a debug session at the crash point.{RESET}\n"
        f"\n"
        f"{CYAN}Available variables:{RESET}\n"
        f"  {DIM}- Local and global context from the crash frame have been{RESET}\n"
        f"  {DIM}  merged into this session's namespace.{RESET}\n"
        f"  {DIM}- Sensitive data (passwords, tokens, secrets) have been{RESET}\n"
        f"  {DIM}  masked for security.{RESET}\n"
        f"\n"
        f"{GREEN}{BOLD}💡 Commands:{RESET}\n"
        f"  {DIM}  • Inspect variables:  type the variable name{RESET}\n"
        f"  {DIM}  • Execute code:       write any Python statement{RESET}\n"
        f"  {DIM}  • Explore locals():   use the built-in locals() function{RESET}\n"
        f"\n"
        f"{RED}{BOLD}⚠️  WARNING:{RESET} {WHITE}This session has full access to the crash state.{RESET}\n"
        f"{WHITE}   Modifying variables may affect subsequent debugging.{RESET}\n"
        f"\n"
        f"{YELLOW}{BOLD}🚪 To exit, type:{RESET} {CYAN}exit(){RESET} {DIM}or press {eof_shortcut}{RESET}\n"
        f"\n"
        f"{RED}{BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{RESET}\n"
        f"\n"
    )
    return banner


def _build_context(
    masked_locals: Dict[str, Any],
    masked_globals: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Merge masked locals and globals into a single context namespace.

    Priority is given to local variables; if a key exists in both
    dictionaries, the local value takes precedence. This mirrors the
    typical Python variable lookup order.

    Args:
        masked_locals: Dictionary of masked local variables from the crash frame.
        masked_globals: Dictionary of masked global variables from the crash frame.

    Returns:
        Merged dictionary with globals as base and locals overriding.
    """
    merged: Dict[str, Any] = {}
    merged.update(masked_globals)
    merged.update(masked_locals)
    return merged


def launch_interactive_shell(merged_context: Dict[str, Any]) -> None:
    """
    Launch an interactive Python REPL with the crash context pre-loaded.

    Uses Python's built-in `code.InteractiveConsole` to provide a full
    interactive session. The merged context (locals + globals from the crash
    frame) is injected as both local and global namespace.

    The session includes:
    - A styled banner with instructions for the developer.
    - All crash-frame variables available for inspection.
    - Full Python execution capabilities for debugging.

    Args:
        merged_context: Dictionary combining masked_locals and masked_globals
                        from the crash frame for injection into the REPL.

    Returns:
        None. The function blocks until the user exits the REPL.

    Example:
        >>> launch_interactive_shell({"x": 10, "y": 0, "result": None})
        # Opens an interactive console where x, y, and result are accessible.
    """
    # Determine OS-specific EOF shortcut
    eof_shortcut: str = "Ctrl + Z then Enter" if sys.platform.startswith("win") else "Ctrl + D"

    # Build the banner
    banner: str = _build_banner(eof_shortcut)

    # Create the interactive console with merged context
    console: code.InteractiveConsole = code.InteractiveConsole(
        locals=merged_context
    )

    # Display the banner
    sys.stdout.write(banner)
    sys.stdout.flush()

    # Set a custom prompt to indicate we're in post-mortem mode
    # Note: We need to use raw_input passthrough since InteractiveConsole
    # manages its own prompt internally
    ps1: str = f"{RED}crash_sight>{RESET} "
    ps2: str = f"{DIM}...{RESET} "

    # Store original prompts
    original_ps1: str = sys.ps1 if hasattr(sys, 'ps1') else ">>> "
    original_ps2: str = sys.ps2 if hasattr(sys, 'ps2') else "... "

    try:
        # Override prompts temporarily
        sys.ps1 = ps1
        sys.ps2 = ps2

        # Launch the interactive session
        console.interact(banner="")
    finally:
        # Restore original prompts
        sys.ps1 = original_ps1
        sys.ps2 = original_ps2


__all__ = ["launch_interactive_shell"]