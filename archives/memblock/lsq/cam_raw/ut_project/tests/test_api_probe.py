"""Temporary coverage capture/plugin source probe."""

import inspect

import pytest


def _src(obj, limit=24000):
    try:
        return inspect.getsource(obj)[:limit]
    except Exception as exc:
        return f"<err {exc}>"


@pytest.mark.selftest
def test_coverage_capture_probe():
    import toffee._coverage_capture as cc
    import toffee._pytest_plugin as pp
    import toffee_ut.pytest_plugin as up

    chunks = []
    chunks.append("=== _coverage_capture ===\n" + _src(cc, 30000))
    chunks.append("=== _pytest_plugin names ===\n" + "\n".join(sorted(n for n in dir(pp) if not n.startswith("__"))))
    for n in dir(pp):
        if n.startswith("__"):
            continue
        obj = getattr(pp, n)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            try:
                s = inspect.getsource(obj)
            except Exception:
                continue
            if any(k in s for k in ("coverage", "CoverGroup", "register_capture", "functional")):
                chunks.append(f"--- pp.{n} ---\n" + s[:12000])
    chunks.append("=== toffee_ut.pytest_plugin names ===\n" + "\n".join(sorted(n for n in dir(up) if not n.startswith("__"))))
    for n in dir(up):
        if n.startswith("__"):
            continue
        obj = getattr(up, n)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            try:
                s = inspect.getsource(obj)
            except Exception:
                continue
            if any(k in s for k in ("coverage", "CoverGroup", "register_capture", "functional", "toffee_register_dut")):
                chunks.append(f"--- up.{n} ---\n" + s[:12000])
    with open("results/_capture_probe.txt", "w") as handle:
        handle.write("\n".join(chunks))
