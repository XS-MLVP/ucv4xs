"""Subprocess-only exception probe for the root native DUT fixture."""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from suites.cache.l2.dut.slice3 import DUTSlice_3Dut


INTENTIONAL_ERROR = "SLICE3_INTENTIONAL_FIXTURE_BODY_ERROR"


def _record_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


@pytest.fixture
def toffee_register_dut():
    """Stand in only for the managed registration hook in this child process."""

    def register(dut):
        assert dut is not None

    return register


@pytest.fixture
def toffee_ut_sim_args():
    """Preserve the managed Verilator constructor arguments for the probe."""

    def render(_dut_class, *sim_args):
        return sim_args

    return render


@pytest.fixture(autouse=True)
def record_native_dut_lifecycle(monkeypatch, request):
    lifecycle = {
        "constructor": [],
        "finish": [],
        "requested_seed": request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))),
    }
    in_destructor = {"value": False}
    original_init = DUTSlice_3Dut.__init__
    original_finish = DUTSlice_3Dut.Finish
    original_del = DUTSlice_3Dut.__del__

    def recording_init(self, *args, **kwargs):
        lifecycle["constructor"].append(
            {
                "args": [_record_value(value) for value in args],
                "kwargs": {
                    key: _record_value(value) for key, value in kwargs.items()
                },
            }
        )
        return original_init(self, *args, **kwargs)

    def recording_finish(self):
        source = "destructor" if in_destructor["value"] else "fixture"
        lifecycle["finish"].append(source)
        return original_finish(self)

    def recording_del(self):
        previous = in_destructor["value"]
        in_destructor["value"] = True
        try:
            return original_del(self)
        finally:
            in_destructor["value"] = previous

    monkeypatch.setattr(DUTSlice_3Dut, "__init__", recording_init)
    monkeypatch.setattr(DUTSlice_3Dut, "Finish", recording_finish)
    monkeypatch.setattr(DUTSlice_3Dut, "__del__", recording_del)

    try:
        yield lifecycle
    finally:
        lifecycle["declared_seed"] = dict(request.node.user_properties).get(
            "toffee_ut_seed"
        )
        lifecycle["explicit_finish_count"] = lifecycle["finish"].count("fixture")
        output = Path(os.environ["SLICE3_NATIVE_DUT_PROBE_LOG"])
        output.write_text(
            json.dumps(lifecycle, indent=2, sort_keys=True),
            encoding="utf-8",
        )


def test_native_dut_fixture_releases_after_body_exception(slice3_native_dut):
    assert type(slice3_native_dut) is DUTSlice_3Dut
    assert slice3_native_dut.GetSimulator() == "verilator"
    raise RuntimeError(INTENTIONAL_ERROR)
