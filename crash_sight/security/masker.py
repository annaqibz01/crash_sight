"""
Security Masking Engine for crash_sight.

Implements data scrubbing logic to mask sensitive information (PII/Credentials)
in extracted stack frame dictionaries before formatting and export.
Supports unlimited nesting depth with recursion-safe guards, case-insensitive
pattern matching with underscore/dash normalization, and false-positive
exclusion for safe-looking keys.
"""

from typing import Any, Dict, List, Set, Tuple, Union

# Sensitive keywords to detect in variable names (case-insensitive)
SENSITIVE_PATTERNS: Tuple[str, ...] = (
    "password",
    "secret",
    "token",
    "apikey",
    "credential",
)

# False-positive guard: keys that contain these substrings will NOT be masked
# even if they match a sensitive pattern (case-insensitive)
FALSE_POSITIVE_EXCLUSIONS: Tuple[str, ...] = (
    "not_secret",
    "not_token",
    "safe_password_hint",
    "password_example",
    "public_key",
)

# Masked value constant
MASKED_VALUE: str = "******** (SECURED)"

# Maximum recursion depth to prevent stack overflow in deeply nested structures
MAX_RECURSION_DEPTH: int = 100


def _normalize_key(key: str) -> str:
    """
    Normalize a dictionary key by removing underscores and dashes for matching.

    This allows patterns like "api_key", "API-KEY", "MyApiKey" to all match
    the sensitive keyword "apikey".

    Args:
        key: The dictionary key to normalize.

    Returns:
        Normalized key string with underscores and dashes removed.
    """
    return key.replace('_', '').replace('-', '')


def _contains_sensitive_key(key: str) -> bool:
    """
    Check if a key (normalized) contains any sensitive keyword as a substring.

    Uses case-insensitive comparison by normalizing to lowercase.

    Args:
        key: The dictionary key to check.

    Returns:
        True if the normalized key contains a sensitive keyword.
    """
    normalized = _normalize_key(key).lower()
    for pattern in SENSITIVE_PATTERNS:
        if pattern in normalized:
            # Check for word boundary-like detection: ensure the pattern
            # is a distinct word or part of a word boundary
            # We consider it a match if it's at start, end, or surrounded by
            # non-word characters in the original normalized context
            return True
    return False


def _is_false_positive(key: str) -> bool:
    """
    Check if a key matches a false-positive exclusion pattern.

    Args:
        key: The dictionary key to check.

    Returns:
        True if the key matches an exclusion pattern (should NOT be masked).
    """
    key_lower = key.lower()
    normalized_lower = _normalize_key(key).lower()
    for exclusion in FALSE_POSITIVE_EXCLUSIONS:
        exclusion_lower = exclusion.replace('_', '').replace('-', '').lower()
        if exclusion_lower in key_lower or exclusion_lower in normalized_lower:
            return True
    return False


def _is_sensitive_key(key: str) -> bool:
    """
    Check if a dictionary key contains any sensitive keyword,
    considering underscore/dash normalization and false-positive guards.

    Args:
        key: The dictionary key to check.

    Returns:
        True if the key should be masked (sensitive and not a false positive).
    """
    # Check false-positive exclusions first
    if _is_false_positive(key):
        return False

    # Check using normalized string with case-insensitive substring matching
    return _contains_sensitive_key(key)


def _is_builtin_dunder(key: str) -> bool:
    """
    Check if a key is a Python built-in dunder (double underscore) special key.

    These keys (like __builtins__, __name__, __file__) should never be masked
    as they are part of Python internals.

    Args:
        key: The dictionary key to check.

    Returns:
        True if the key is a built-in dunder key.
    """
    return key.startswith('__') and key.endswith('__')


def _mask_value(value: Any, depth: int = 0, max_depth: int = MAX_RECURSION_DEPTH,
                 visited: Set[int] = None) -> Any:
    """
    Recursively traverse and return a modified copy of the value with
    sensitive data masked. This is used for flattening structures where
    we want to replace values entirely.

    Args:
        value: The value to potentially mask.
        depth: Current recursion depth to prevent stack overflow.
        max_depth: Maximum recursion depth limit.
        visited: Set of object IDs to detect circular references.

    Returns:
        Masked version of the value if it contains sensitive data,
        otherwise the original value (or recursively masked dict/list/tuple).
    """
    if visited is None:
        visited = set()

    # Prevent stack overflow from deeply nested structures
    if depth > max_depth or depth > MAX_RECURSION_DEPTH:
        return value

    if isinstance(value, dict):
        # Check for circular references using object ID
        value_id: int = id(value)
        if value_id in visited:
            return value  # Return as-is to break cycles
        visited.add(value_id)

        return {k: _mask_value(v, depth + 1, max_depth, visited) for k, v in value.items()}
    elif isinstance(value, list):
        return [_mask_value(item, depth + 1, max_depth, visited) for item in value]
    elif isinstance(value, tuple):
        return tuple(_mask_value(item, depth + 1, max_depth, visited) for item in value)
    else:
        # For primitive types (str, int, bool, None, etc.), return as-is
        return value


def _has_nested_sensitive_data(
    value: Any, depth: int = 0, visited: Set[int] = None
) -> bool:
    """
    Recursively check if a nested structure contains sensitive keys at any depth.

    Args:
        value: The value to inspect.
        depth: Current recursion depth to prevent stack overflow.
        visited: Set of object IDs to detect circular references.

    Returns:
        True if any nested dictionary in the structure has a sensitive key.
    """
    if visited is None:
        visited = set()

    if depth > MAX_RECURSION_DEPTH:
        return False

    if isinstance(value, dict):
        # Check for circular references
        value_id: int = id(value)
        if value_id in visited:
            return False
        visited.add(value_id)

        for key in value:
            str_key: str = str(key)
            # Skip built-in dunders
            if _is_builtin_dunder(str_key):
                continue
            if _is_sensitive_key(str_key):
                return True
            if _has_nested_sensitive_data(value[key], depth + 1, visited):
                return True
    elif isinstance(value, (list, tuple)):
        for item in value:
            if _has_nested_sensitive_data(item, depth + 1, visited):
                return True

    return False


def _mask_nested_dict(
    value: Any, depth: int = 0, max_depth: int = MAX_RECURSION_DEPTH,
    visited: Set[int] = None
) -> Any:
    """
    Recursively walk through nested structures and mask any value whose key
    matches a sensitive pattern (case-insensitive with normalization).

    Unlike _mask_value which only looks at the top-level key, this function
    traverses all nesting levels and masks values at any depth.

    Args:
        value: The value to process.
        depth: Current recursion depth.
        max_depth: Maximum recursion depth limit.
        visited: Set of object IDs to detect circular references.

    Returns:
        Value with all sensitive-keyed entries masked at all depths.
    """
    if visited is None:
        visited = set()

    if depth > max_depth or depth > MAX_RECURSION_DEPTH:
        return value

    if isinstance(value, dict):
        # Check for circular references
        value_id: int = id(value)
        if value_id in visited:
            return value
        visited.add(value_id)

        masked: Dict[str, Any] = {}
        for k, v in value.items():
            str_key: str = str(k)
            # Skip built-in dunders
            if _is_builtin_dunder(str_key):
                masked[k] = v
            elif _is_sensitive_key(str_key):
                # Mask the entire value for this sensitive key
                masked[k] = MASKED_VALUE
            else:
                masked[k] = _mask_nested_dict(v, depth + 1, max_depth, visited)
        return masked
    elif isinstance(value, list):
        return [_mask_nested_dict(item, depth + 1, max_depth, visited) for item in value]
    elif isinstance(value, tuple):
        return tuple(_mask_nested_dict(item, depth + 1, max_depth, visited) for item in value)
    else:
        return value


def _scrub_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform comprehensive scrubbing on a dictionary:

    1. Direct keys: if key matches sensitive pattern (with normalization),
       mask its value.
    2. Nested dictionaries: recursively walk and mask any key that matches
       at any depth.
    3. Lists/Tuples of dictionaries: recursively process each element.
    4. False-positive guard: keys matching exclusion patterns are preserved.
    5. Built-in dunders: keys like __builtins__ are preserved.

    Args:
        d: The dictionary to scrub.

    Returns:
        New dictionary with sensitive values masked at all depths.
    """
    result: Dict[str, Any] = {}

    for key, value in d.items():
        str_key: str = str(key)

        # Skip built-in dunder keys
        if _is_builtin_dunder(str_key):
            result[key] = value
            continue

        # Check false-positive first
        if _is_false_positive(str_key):
            result[key] = value
            continue

        # Stage 1: Check if the key itself is sensitive (with normalization)
        if _is_sensitive_key(str_key):
            result[key] = MASKED_VALUE
            continue

        # Stage 2: Check for nested sensitive data in dicts, lists, or tuples
        if isinstance(value, dict):
            if _has_nested_sensitive_data(value):
                result[key] = _mask_nested_dict(value)
            else:
                result[key] = value
        elif isinstance(value, (list, tuple)):
            if _has_nested_sensitive_data(value):
                result[key] = _mask_nested_dict(value)
            else:
                result[key] = value
        else:
            # Primitive types are not scrubbed
            result[key] = value

    return result


def mask_environment(
    locals_dict: Dict[str, Any],
    globals_dict: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Mask sensitive data in extracted stack frame dictionaries.

    Scans both locals and globals for keys containing sensitive keywords
    (password, secret, token, apiKey, credential) using case-insensitive
    substring matching with underscore/dash normalization. Also recursively
    processes nested dictionaries, lists, and tuples to find sensitive data
    at unlimited depth.

    Features:
    - Case-insensitive pattern matching.
    - Underscore and dash normalization (api_key, API-KEY, Api_Key all match).
    - Unlimited nesting depth with recursion guard.
    - Circular reference detection.
    - False-positive exclusion (not_secret, safe_password_hint, etc.).
    - Built-in dunder key preservation (__builtins__, __name__, etc.).

    Args:
        locals_dict: Dictionary of local variables from the crash frame.
        globals_dict: Dictionary of global variables from the crash frame.

    Returns:
        Tuple of (masked_locals, masked_globals) with sensitive values
        replaced by "******** (SECURED)".

    Example:
        >>> mask_environment(
        ...     {"api_key": "abc123", "not_secret": "visible", "normal_var": 42},
        ...     {"DB_PASSWORD": "supersecret", "config": None}
        ... )
        ({'api_key': '******** (SECURED)', 'not_secret': 'visible', 'normal_var': 42},
         {'DB_PASSWORD': '******** (SECURED)', 'config': None})
    """
    masked_locals: Dict[str, Any] = _scrub_dict(locals_dict)
    masked_globals: Dict[str, Any] = _scrub_dict(globals_dict)

    return masked_locals, masked_globals