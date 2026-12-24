"""Temporary Toffee trigger/reactor probe (not a DUT functional test)."""

import inspect
from pathlib import Path

import pytest

OUT = Path(__file__).resolve().parent.parent / "_toffee_api_probe.txt"


def _src(obj):
    try:
        return inspect.getsource(obj)
    except Exception as exc:  # noqa: BLE001
        return f"SRCERR {exc}"


@pytest.mark.selftest
def test_introspect_triggers():
    import toffee.triggers as tt
    import toffee.reactor as tr

    lines = []
    for name in dir(tt):
        obj = getattr(tt, name)
        if getattr(obj, "__module__", "") == "toffee.triggers" and inspect.isclass(obj):
            lines.append(f"===== TRIGGER {name} {obj}")
            lines.append(_src(obj))
    for name in ("current_reactor", "bind_reactor", "reset_reactor", "current_domain"):
        obj = getattr(tr, name, None)
        lines.append(f"===== REACTOR_FN {name} {obj}")
        if obj is not None:
            lines.append(_src(obj))
    OUT.write_text("\n".join(str(line) for line in lines), encoding="utf-8")
