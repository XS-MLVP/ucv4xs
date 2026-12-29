"""Runtime checks for the root native Slice_3 DUT fixture."""

import os

from inspect import getfile
import json
from pathlib import Path
from suites.cache.l2 import ROOT
from typing import Any

import pytest

from suites.cache.l2.dut.slice3 import DUTSlice_3Dut


def _record_value(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


@pytest.fixture(autouse=True)
def observe_native_dut_lifecycle(monkeypatch, request, tmp_path):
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

    yield lifecycle

    lifecycle["declared_seed"] = dict(request.node.user_properties).get(
        "toffee_ut_seed"
    )
    lifecycle["explicit_finish_count"] = lifecycle["finish"].count("fixture")
    output = tmp_path / "native-dut-normal-lifecycle.json"
    output.write_text(
        json.dumps(lifecycle, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    assert lifecycle["declared_seed"] == lifecycle["requested_seed"], lifecycle
    assert lifecycle["explicit_finish_count"] == 1, lifecycle


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_uses_real_package_and_finishes(
    slice3_native_dut, request, observe_native_dut_lifecycle
):
    lifecycle = observe_native_dut_lifecycle
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    package_init = Path(getfile(DUTSlice_3Dut)).resolve()
    expected_init = (
        ROOT / "dut" / "slice3" / "__init__.py"
    )

    assert type(slice3_native_dut) is DUTSlice_3Dut
    assert package_init == expected_init.resolve()
    assert slice3_native_dut.GetSimulator() == "verilator"
    assert hasattr(slice3_native_dut, "clock")
    assert hasattr(slice3_native_dut, "reset")

    assert len(lifecycle["constructor"]) == 1, lifecycle
    constructor = lifecycle["constructor"][0]
    native_args = [*constructor["args"], *constructor["kwargs"].values()]
    seed_token = f"+verilator+seed+{seed}"
    assert any(
        isinstance(value, str) and seed_token in value for value in native_args
    ), lifecycle
