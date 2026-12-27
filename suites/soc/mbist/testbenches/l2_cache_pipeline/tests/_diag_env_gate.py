"""Structural selftest for the environment lifecycle entry points."""

import ast
from pathlib import Path

import pytest

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.runtime import L2CacheEnvironment, open_env


pytestmark = pytest.mark.selftest


def test_environment_exposes_explicit_async_lifecycle():
    assert callable(open_env)
    assert callable(getattr(L2CacheEnvironment, "__aenter__", None))
    assert callable(getattr(L2CacheEnvironment, "__aexit__", None))

    env_dir = Path(__file__).resolve().parents[1] / 'env'
    for path in sorted(env_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or node.exc is None:
                continue
            exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            name = exc.id if isinstance(exc, ast.Name) else getattr(exc, "attr", "")
            assert name != "NotImplementedError", f"{path.name}:{node.lineno}"
