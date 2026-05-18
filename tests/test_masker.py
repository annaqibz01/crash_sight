"""
Unit tests for crash_sight.security.masker module.

Tests the mask_environment function's ability to:
- Mask sensitive keys (password, secret, token, apiKey, credential) case-insensitively
- Handle nested dictionaries and lists with sensitive data
- Preserve non-sensitive variables unchanged
- Handle edge cases like empty dicts, None values, and mixed types
"""

import unittest
from typing import Any, Dict, Tuple

from crash_sight.security.masker import mask_environment, MASKED_VALUE


class TestMaskEnvironment(unittest.TestCase):
    """Test suite for mask_environment function."""

    def setUp(self) -> None:
        """Set up common test data."""
        self.safe_locals: Dict[str, Any] = {
            "username": "john_doe",
            "age": 30,
            "items": [1, 2, 3],
        }
        self.safe_globals: Dict[str, Any] = {
            "DEBUG": True,
            "VERSION": "1.0.0",
            "config": {"timeout": 30, "retry": 3},
        }

    # ── Basic Sensitive Key Masking Tests ─────────────────────────────────

    def test_mask_password_key(self) -> None:
        """Test masking of a direct 'password' key."""
        locals_dict: Dict[str, Any] = {"password": "super_secret_123"}
        globals_dict: Dict[str, Any] = {}

        masked_locals, masked_globals = mask_environment(locals_dict, globals_dict)

        self.assertEqual(masked_locals["password"], MASKED_VALUE)
        self.assertEqual(masked_locals, {"password": MASKED_VALUE})

    def test_mask_apikey_key_case_insensitive(self) -> None:
        """Test case-insensitive masking of 'apiKey' variants."""
        test_cases = [
            ("apiKey", "abc123"),
            ("APIKEY", "xyz789"),
            ("apikey", "test_key_456"),
            ("Api_Key", "value1"),
            ("MY_API_KEY", "value2"),
        ]

        for key, value in test_cases:
            with self.subTest(key=key):
                locals_dict: Dict[str, Any] = {key: value}
                masked_locals, _ = mask_environment(locals_dict, {})
                self.assertEqual(
                    masked_locals[key],
                    MASKED_VALUE,
                    f"Failed to mask key: {key}",
                )

    def test_mask_secret_key(self) -> None:
        """Test masking of 'secret' key."""
        locals_dict: Dict[str, Any] = {"secret_key": "my_secret_value"}
        masked_locals, _ = mask_environment(locals_dict, {})
        self.assertEqual(masked_locals["secret_key"], MASKED_VALUE)

    def test_mask_token_key(self) -> None:
        """Test masking of 'token' key."""
        locals_dict: Dict[str, Any] = {"access_token": "eyJhbGciOiJIUzI1NiJ9"}
        masked_locals, _ = mask_environment(locals_dict, {})
        self.assertEqual(masked_locals["access_token"], MASKED_VALUE)

    def test_mask_credential_key(self) -> None:
        """Test masking of 'credential' key."""
        locals_dict: Dict[str, Any] = {"credential": "admin:pass123"}
        masked_locals, _ = mask_environment(locals_dict, {})
        self.assertEqual(masked_locals["credential"], MASKED_VALUE)

    # ── Nested Dictionary Tests ──────────────────────────────────────────

    def test_mask_nested_dict_sensitive_key(self) -> None:
        """Test masking sensitive keys inside nested dictionaries."""
        locals_dict: Dict[str, Any] = {
            "config": {
                "api_key": "nested_secret_123",
                "timeout": 30,
                "nested": {
                    "password": "deep_secret",
                    "normal": "keep_me",
                },
            },
            "normal_var": 42,
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        # Check that sensitive nested keys are masked
        self.assertEqual(masked_locals["config"]["api_key"], MASKED_VALUE)
        self.assertEqual(masked_locals["config"]["nested"]["password"], MASKED_VALUE)

        # Check that non-sensitive nested values are preserved
        self.assertEqual(masked_locals["config"]["timeout"], 30)
        self.assertEqual(masked_locals["config"]["nested"]["normal"], "keep_me")
        self.assertEqual(masked_locals["normal_var"], 42)

    def test_mask_nested_list_with_dicts(self) -> None:
        """Test masking sensitive keys inside lists of dictionaries."""
        locals_dict: Dict[str, Any] = {
            "users": [
                {"name": "Alice", "token": "alice_token_123"},
                {"name": "Bob", "secret": "bob_secret_456"},
                {"name": "Charlie", "age": 25},
            ]
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        # Check sensitive keys are masked
        self.assertEqual(masked_locals["users"][0]["token"], MASKED_VALUE)
        self.assertEqual(masked_locals["users"][1]["secret"], MASKED_VALUE)

        # Check non-sensitive data preserved
        self.assertEqual(masked_locals["users"][0]["name"], "Alice")
        self.assertEqual(masked_locals["users"][1]["name"], "Bob")
        self.assertEqual(masked_locals["users"][2], {"name": "Charlie", "age": 25})

    def test_mask_deeply_nested_dict(self) -> None:
        """Test masking in deeply nested dictionaries (3+ levels)."""
        locals_dict: Dict[str, Any] = {
            "level1": {
                "level2": {
                    "level3": {
                        "api_key": "deep_secret",
                        "normal_data": "visible",
                    }
                }
            }
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        self.assertEqual(
            masked_locals["level1"]["level2"]["level3"]["api_key"],
            MASKED_VALUE,
        )
        self.assertEqual(
            masked_locals["level1"]["level2"]["level3"]["normal_data"],
            "visible",
        )

    # ── Globals Tests ────────────────────────────────────────────────────

    def test_mask_globals_separately(self) -> None:
        """Test that globals are masked independently from locals."""
        locals_dict: Dict[str, Any] = {"normal": 1, "password": "local_secret"}
        globals_dict: Dict[str, Any] = {"normal": 2, "token": "global_token"}

        masked_locals, masked_globals = mask_environment(locals_dict, globals_dict)

        # Locals
        self.assertEqual(masked_locals["password"], MASKED_VALUE)
        self.assertEqual(masked_locals["normal"], 1)

        # Globals
        self.assertEqual(masked_globals["token"], MASKED_VALUE)
        self.assertEqual(masked_globals["normal"], 2)

    def test_mask_globals_password(self) -> None:
        """Test masking password in globals."""
        locals_dict: Dict[str, Any] = {}
        globals_dict: Dict[str, Any] = {"DB_PASSWORD": "supersecret"}

        _, masked_globals = mask_environment(locals_dict, globals_dict)
        self.assertEqual(masked_globals["DB_PASSWORD"], MASKED_VALUE)

    # ── Edge Case Tests ──────────────────────────────────────────────────

    def test_empty_dicts(self) -> None:
        """Test that empty dictionaries are handled correctly."""
        masked_locals, masked_globals = mask_environment({}, {})

        self.assertEqual(masked_locals, {})
        self.assertEqual(masked_globals, {})

    def test_no_sensitive_data(self) -> None:
        """Test that non-sensitive data passes through unchanged."""
        locals_dict: Dict[str, Any] = {
            "counter": 10,
            "name": "test",
            "items": [1, 2, 3],
            "config": {"enabled": True, "count": 5},
        }
        globals_dict: Dict[str, Any] = {
            "VERSION": "2.0.0",
            "PI": 3.14159,
        }

        masked_locals, masked_globals = mask_environment(locals_dict, globals_dict)

        self.assertEqual(masked_locals, locals_dict)
        self.assertEqual(masked_globals, globals_dict)

    def test_mixed_sensitive_and_normal(self) -> None:
        """Test that normal variables are preserved alongside masked ones."""
        locals_dict: Dict[str, Any] = {
            "password": "secret123",
            "username": "admin",
            "age": 25,
            "token": "abc",
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        self.assertEqual(masked_locals["password"], MASKED_VALUE)
        self.assertEqual(masked_locals["token"], MASKED_VALUE)
        self.assertEqual(masked_locals["username"], "admin")
        self.assertEqual(masked_locals["age"], 25)

    def test_none_values(self) -> None:
        """Test that None values are preserved when key is not sensitive."""
        locals_dict: Dict[str, Any] = {"normal": None, "password": None}

        masked_locals, _ = mask_environment(locals_dict, {})

        # Non-sensitive key with None value preserved
        self.assertIsNone(masked_locals["normal"])
        # Sensitive key masked even if value is None
        self.assertEqual(masked_locals["password"], MASKED_VALUE)

    def test_numeric_and_boolean_values(self) -> None:
        """Test that numeric and boolean values are handled correctly."""
        locals_dict: Dict[str, Any] = {
            "count": 100,
            "is_active": True,
            "ratio": 3.14,
            "secret_pin": 1234,
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        self.assertEqual(masked_locals["count"], 100)
        self.assertTrue(masked_locals["is_active"])
        self.assertEqual(masked_locals["ratio"], 3.14)
        # Secret pin should be masked (key contains 'secret')
        self.assertEqual(masked_locals["secret_pin"], MASKED_VALUE)

    def test_partial_key_match(self) -> None:
        """Test that keys partially containing sensitive words are masked."""
        locals_dict: Dict[str, Any] = {
            "my_password_hash": "hashed_value",
            "token_generator": "some_class",
            "not_secret_at_all": "visible",
            "credential_store": "vault",
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        # Keys containing sensitive substrings
        self.assertEqual(masked_locals["my_password_hash"], MASKED_VALUE)
        self.assertEqual(masked_locals["token_generator"], MASKED_VALUE)
        self.assertEqual(masked_locals["credential_store"], MASKED_VALUE)

        # Non-sensitive key preserved
        self.assertEqual(masked_locals["not_secret_at_all"], "visible")

    def test_tuple_with_sensitive_dict(self) -> None:
        """Test masking inside tuples containing dictionaries."""
        locals_dict: Dict[str, Any] = {
            "data": (
                {"name": "item1", "password": "secret1"},
                {"name": "item2", "token": "secret2"},
            )
        }

        masked_locals, _ = mask_environment(locals_dict, {})

        # Check sensitive entries masked in tuple's dicts
        self.assertEqual(
            masked_locals["data"][0]["password"],
            MASKED_VALUE,
        )
        self.assertEqual(
            masked_locals["data"][1]["token"],
            MASKED_VALUE,
        )
        # Non-sensitive entries preserved
        self.assertEqual(masked_locals["data"][0]["name"], "item1")
        self.assertEqual(masked_locals["data"][1]["name"], "item2")

    def test_max_recursion_depth(self) -> None:
        """Test that extremely deep nesting doesn't cause infinite recursion."""
        # Build a deeply nested structure (15 levels)
        nested: Dict[str, Any] = {"password": "deep_secret"}
        for _ in range(15):
            nested = {"level": nested}

        locals_dict: Dict[str, Any] = {"deep": nested}

        # This should not raise RecursionError
        masked_locals, _ = mask_environment(locals_dict, {})

        # The innermost sensitive value should still be masked
        current = masked_locals["deep"]
        for _ in range(15):
            current = current["level"]
        self.assertEqual(current["password"], MASKED_VALUE)

    def test_return_type(self) -> None:
        """Test that function returns a tuple of two dictionaries."""
        result = mask_environment({}, {})
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        self.assertIsInstance(result[0], dict)
        self.assertIsInstance(result[1], dict)


if __name__ == "__main__":
    unittest.main()