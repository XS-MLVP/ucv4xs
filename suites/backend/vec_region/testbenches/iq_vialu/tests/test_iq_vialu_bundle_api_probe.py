"""Temporary read-only introspection of the installed Toffee runtime API."""

import inspect

import pytest

import toffee


def _dump(name, obj, lines):
    lines.append(f"==== {name} ====")
    lines.append(f"repr: {obj!r}")
    try:
        lines.append(f"sig: {inspect.signature(obj)}")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"sig-error: {exc}")
    try:
        src = inspect.getsource(obj)
        lines.append("source:")
        lines.append(src[:6000])
    except Exception as exc:  # noqa: BLE001
        lines.append(f"source-error: {exc}")
    lines.append("")


@pytest.mark.selftest
def test_probe_toffee_bundle_api():
    import toffee.components as components
    import toffee.triggers as triggers
    import toffee.execution as execution

    lines = []
    for name in ("Transfer", "ClockCycles", "CompiledTrigger"):
        obj = getattr(toffee, name, None)
        if obj is None:
            lines.append(f"{name}: MISSING")
            continue
        _dump(name, obj, lines)
    tr = toffee.Transfer
    lines.append("Transfer attrs: " + ", ".join(n for n in dir(tr) if not n.startswith("_")))
    lines.append("ClockCycles awaitable: " + str(hasattr(triggers.ClockCycles, "__await__")))
    lines.append("Execution dir: " + ", ".join(n for n in dir(execution.Execution) if not n.startswith("_")))
    with open("results/toffee_api_probe4.txt", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    assert True
