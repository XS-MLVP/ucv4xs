"""SC-BIND structural check for the registered native CoupledL2 wrapper."""

from ucv.runtime import historical_path

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from ..env.bundle import KEYWORD_INPUTS

from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.bundle import CoupledL2Bundle, Field


class _NativeBindingView:
    """Delegate to the same native ports with an optional wrong logical binding."""

    def __init__(self, dut, **aliases):
        self._dut = dut
        self._aliases = aliases

    def __getattr__(self, name):
        return getattr(self._dut, self._aliases.get(name, name))


def _assert_quiescent(inputs):
    nonzero = {}
    for name, pin in inputs.items():
        value = pin.value
        if value != 0:
            nonzero[name] = value
    assert not nonzero, f"SC-BIND expected stopped clocks and quiet inputs: {nonzero}"


@pytest.mark.bind
@pytest.mark.scenario("SC-BIND")
def test_native_port_binding_matches_inventory(coupled_l2_native_dut):
    """Check public port binding after local startup, without issuing traffic."""
    port_table = (
        historical_path("l2", "coupled_l2")
        / "operator_inputs/rtl2spec/evidence/ports.csv"
    )
    with port_table.open(encoding="utf-8", newline="") as source:
        expected = tuple(
            Field(name=row["name"], width=int(row["width"]), direction=row["direction"])
            for row in csv.DictReader(source)
        )

    assert len(expected) == 321
    expected += tuple(Field(name, 1, "input") for name in KEYWORD_INPUTS)
    assert sum(field.direction == "input" for field in expected) == 155
    assert sum(field.direction == "output" for field in expected) == 170

    # The root fixture releases local reset at the low phase with every input
    # zero. This includes both clocks, DFT controls and all producer inputs.
    clock = coupled_l2_native_dut.GetXClock()
    start_tick = clock.GetHalfTick()
    port = coupled_l2_native_dut.GetXPort()
    pins = {name: port[name] for name in port.GetKeys()}
    inputs = {name: pin for name, pin in pins.items() if pin.IsInIO()}
    _assert_quiescent(inputs)

    coverage = CoupledL2Coverage()
    bind_group = coverage.groups["G-BIND"]
    assert bind_group.report()["samples"] == 0

    # Compare live pin identities, names, directions and widths to the inventory.
    binding = CoupledL2Bundle(coupled_l2_native_dut, expected)
    assert len(binding.metadata) == len(pins) == 325
    assert len(inputs) == 155
    assert sum(pin.IsOutIO() for pin in pins.values()) == 170

    # Use another binding view for comparator controls so the real bundle keeps
    # its exclusive owner. Each control changes one item and writes no pins.
    wrong_lane = _NativeBindingView(coupled_l2_native_dut, auto_in_0_a_valid="auto_in_1_a_valid")
    with pytest.raises(ValueError, match=r"^auto_in_0_a_valid: native port alias") as alias:
        CoupledL2Bundle(wrong_lane, expected)

    control_view = _NativeBindingView(coupled_l2_native_dut)
    missing = tuple(field for field in expected if field.name != "io_l2Miss")
    with pytest.raises(ValueError, match=r"ports differ: missing=\[\], unexpected=\['io_l2Miss'\]") as omitted:
        CoupledL2Bundle(control_view, missing)

    data_port = "io_lcreditCHI_rx_dat_flit"
    narrowed = tuple(
        replace(field, width=field.width - 1) if field.name == data_port else field
        for field in expected
    )
    with pytest.raises(ValueError, match=rf"^{data_port}: expected width 421, got 422$") as width:
        CoupledL2Bundle(control_view, narrowed)

    assert clock.GetHalfTick() == start_tick, "SC-BIND advanced the functional clock"
    _assert_quiescent(inputs)

    # Only the completed comparison of the unmodified native binding earns a
    # structural hit. Comparator controls never feed the official sampler.
    assert bind_group.report()["samples"] == 0
    coverage.sample(Observation(
        "SC-BIND", "exact_port_metadata", start_tick // 2, SamplePhase.BIND,
        "native.XPort:metadata",
    ))
    report = bind_group.report()
    assert report["samples"] == 1
    assert report["points"][0]["counts"] == {"exact_port_metadata": 1}
    assert not report["has_illegal"]
    print(f"SC-BIND tick={start_tick}, all inputs quiet, ports=325 inputs=155 outputs=170")
    print(f"SC-BIND rejected controls: {alias.value} | {omitted.value} | {width.value}")
