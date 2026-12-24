#coding=utf8
"""Bundle port-contract self-checks (facility evidence, not DUT functional PASS).

These tests exercise the physical port layer only.  The real-DUT case proves
that the canonical 12 fields bind to the actually exported pins with the
declared direction and width.  The negative cases prove that missing, extra,
duplicate, wrong-direction, wrong-width, read-only and claim-conflict inputs
are rejected at the Bundle boundary rather than silently padded.
"""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from suites.backend.ctrl.testbenches.gpa_mem.coverage import PIN_NAMES, PIN_WIDTHS
from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTGPAMem = _ucv_load_dut_class('gpa_mem')
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm_attr as _ucv_load_xspcomm_attr
XData = _ucv_load_xspcomm_attr('gpa_mem', 'XData')

from suites.backend.ctrl.testbenches.gpa_mem.env.bundle import (
    GPAMemBundle,
    default_schema,
    DirectionMismatchError,
    DuplicatePortError,
    ExtraPortError,
    MissingPortError,
    OwnershipConflictError,
    PORT_DIRECTIONS,
    OWNER_BY_FIELD,
    ReadonlyPortError,
    WidthMismatchError,
)


def _fake_root(direction_overrides=None, width_overrides=None):
    direction_overrides = direction_overrides or {}
    width_overrides = width_overrides or {}
    attrs = {}
    for name in PIN_NAMES:
        width = width_overrides.get(name, PIN_WIDTHS[name])
        direction = direction_overrides.get(name, PORT_DIRECTIONS[name])
        native = XData.In if direction == "input" else XData.Out
        attrs[name] = XData(width, native)
    return SimpleNamespace(**attrs)


@pytest.mark.selftest
def test_real_bundle_binds_exactly_the_twelve_pins():
    dut = DUTGPAMem()
    try:
        bundle = GPAMemBundle(dut)
        assert len(bundle) == 12
        assert set(bundle) == set(PIN_NAMES)
        assert tuple(bundle.input_names) == tuple(
            name for name in PIN_NAMES if PORT_DIRECTIONS[name] == "input"
        )
        assert tuple(bundle.output_names) == tuple(
            name for name in PIN_NAMES if PORT_DIRECTIONS[name] == "output"
        )
        for name in PIN_NAMES:
            spec = bundle.specs[name]
            assert spec.direction == PORT_DIRECTIONS[name]
            assert spec.width == PIN_WIDTHS[name]
            assert spec.owner == OWNER_BY_FIELD[name]
            assert spec.readonly is (spec.direction == "output")
        snapshot = bundle.sample()
        assert set(snapshot) == set(PIN_NAMES)
        assert set(bundle.sample_outputs()) == set(bundle.output_names)
    finally:
        dut.Finish()


@pytest.mark.selftest
def test_missing_field_is_rejected_before_binding():
    schema = dict(default_schema())
    del schema["clock"]
    with pytest.raises(MissingPortError):
        GPAMemBundle(_fake_root(), schema)


@pytest.mark.selftest
def test_extra_field_is_rejected():
    schema = dict(default_schema())
    schema["invented_pin"] = replace(
        schema["clock"], name="invented_pin", source="invented_pin"
    )
    with pytest.raises(ExtraPortError):
        GPAMemBundle(_fake_root(), schema)


@pytest.mark.selftest
def test_duplicate_physical_source_is_rejected():
    schema = dict(default_schema())
    schema["io_fromIFU_gpAddrMem_waddr"] = replace(
        schema["io_fromIFU_gpAddrMem_waddr"],
        source="io_fromIFU_gpAddrMem_wen",
    )
    with pytest.raises(DuplicatePortError):
        GPAMemBundle(_fake_root(), schema)


@pytest.mark.selftest
def test_direction_mismatch_is_rejected():
    root = _fake_root(
        direction_overrides={"io_fromIFU_gpAddrMem_waddr": "output"}
    )
    with pytest.raises(DirectionMismatchError):
        GPAMemBundle(root)


@pytest.mark.selftest
def test_width_mismatch_is_rejected():
    root = _fake_root(width_overrides={"io_fromIFU_gpAddrMem_waddr": 5})
    with pytest.raises(WidthMismatchError):
        GPAMemBundle(root)


@pytest.mark.selftest
def test_output_drive_is_rejected():
    bundle = GPAMemBundle(_fake_root())
    with pytest.raises(ReadonlyPortError):
        bundle.drive({"io_exceptionReadData_gpaddr": 0})


@pytest.mark.selftest
def test_second_owner_claim_is_a_conflict():
    bundle = GPAMemBundle(_fake_root())
    bundle.claim("write_driver", ["io_fromIFU_gpAddrMem_wen"])
    with pytest.raises(OwnershipConflictError):
        bundle.claim("other_driver", ["io_fromIFU_gpAddrMem_wen"])
    bundle.release("write_driver")
    bundle.claim("other_driver", ["io_fromIFU_gpAddrMem_wen"])


@pytest.mark.selftest
def test_unknown_claim_field_is_rejected():
    bundle = GPAMemBundle(_fake_root())
    with pytest.raises(ExtraPortError):
        bundle.claim("driver", ["clock", "unknown_pin"])
