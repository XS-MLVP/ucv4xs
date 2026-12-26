"""Test-layer fixture helpers for SelectOldest.

Root conftest.py remains the single fixture registration point; this module
only re-exports the environment factory for test modules that need explicit
construction in negative self-checks.
"""

from env import SelectOldestEnv, create_env

__all__ = ["SelectOldestEnv", "create_env"]
