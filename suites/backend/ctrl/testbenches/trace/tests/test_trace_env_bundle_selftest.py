"""Bundle port-mapping and ownership self-check for the Trace environment.

This validates the real exported pin surface and the environment's mapping
contract.  It is infrastructure evidence only (``selftest``) and is not DUT
functional coverage.
"""

import pytest

from suites.backend.ctrl.testbenches.trace.env.bundle import (
    TRACE_PORT_CATALOG,
    PortOwnership,
    PortSpec,
    TracePortError,
    build_trace_bundles,
    validate_trace_ports,
)

pytestmark = pytest.mark.selftest


def test_catalog_matches_real_export_surface(trace__native_dut):
    native_dut = trace__native_dut
    bundles = build_trace_bundles(native_dut)

    assert len(TRACE_PORT_CATALOG) == 74
    assert sum(spec.direction == "in" for spec in TRACE_PORT_CATALOG) == 52
    assert sum(spec.direction == "out" for spec in TRACE_PORT_CATALOG) == 22
    assert len(bundles.ports) == 74

    assert set(bundles.inputs.keys()) == {"clock", "reset", "encoder", "rob"}
    assert set(bundles.outputs.keys()) == {"pcMem", "encoder", "rob"}

    rob_blocks = bundles.inputs.get("rob").get("blocks")
    assert len(rob_blocks) == 8
    assert set(rob_blocks[0].keys()) == {
        "valid",
        "ftqIdx",
        "ftqOffset",
        "itype",
        "iretire",
        "ilastsize",
    }
    pc_blocks = bundles.outputs.get("pcMem").get("blocks")
    assert len(pc_blocks) == 3
    assert set(pc_blocks[0].keys()) == {"valid", "ftqIdx"}
    enc_blocks = bundles.outputs.get("encoder").get("blocks")
    assert len(enc_blocks) == 3
    assert set(enc_blocks[0].keys()) == {
        "valid",
        "ftqOffset",
        "itype",
        "iretire",
        "ilastsize",
    }

    sampled = bundles.inputs.sample().as_dict()
    assert sampled["encoder"]["enable"] in (0, 1)
    assert sampled["rob"]["blocks"][0]["ftqIdx"] is not None
    out_sampled = bundles.outputs.sample().as_dict()
    assert out_sampled["rob"]["commit"] in (0, 1)


def test_missing_exported_field_is_rejected(trace__native_dut):
    native_dut = trace__native_dut
    catalog = (PortSpec("missing", "io_missing_pin", "in", 1),)
    with pytest.raises(TracePortError, match="missing exported port io_missing_pin"):
        validate_trace_ports(native_dut, catalog)


def test_width_mismatch_is_rejected(trace__native_dut):
    native_dut = trace__native_dut
    catalog = (
        PortSpec(
            "rob.blocks[0].ftqIdx",
            "io_in_fromRob_blocks_0_bits_ftqIdx_value",
            "in",
            5,
        ),
    )
    with pytest.raises(TracePortError, match="width mismatch"):
        validate_trace_ports(native_dut, catalog)


def test_direction_mismatch_is_rejected(trace__native_dut):
    native_dut = trace__native_dut
    catalog = (
        PortSpec("rob.blocks[0].valid", "io_in_fromRob_blocks_0_valid", "out", 1),
    )
    with pytest.raises(TracePortError, match="direction mismatch"):
        validate_trace_ports(native_dut, catalog)


def test_duplicate_pin_mapping_is_rejected(trace__native_dut):
    native_dut = trace__native_dut
    catalog = (
        PortSpec("first", "io_in_fromRob_blocks_0_valid", "in", 1),
        PortSpec("second", "io_in_fromRob_blocks_0_valid", "in", 1),
    )
    with pytest.raises(TracePortError, match="duplicate physical pin claim"):
        validate_trace_ports(native_dut, catalog)


def test_claim_conflict_and_direction_are_rejected():
    ownership = PortOwnership()
    ownership.claim("rob.blocks[0].valid", "rob_driver", "drive")
    with pytest.raises(TracePortError, match="claim conflict"):
        ownership.claim("rob.blocks[0].valid", "second_driver", "drive")

    with pytest.raises(TracePortError, match="cannot drive out port"):
        ownership.claim("pcMem.blocks[0].valid", "pc_driver", "drive")

    with pytest.raises(TracePortError, match="unknown logical port claim"):
        ownership.claim("not.a.real.field", "x", "drive")


def test_multiple_observers_are_allowed():
    ownership = PortOwnership()
    ownership.claim("pcMem.blocks[0].valid", "scoreboard", "observe")
    ownership.claim("pcMem.blocks[0].valid", "coverage", "observe")
    assert ownership.claims_of("pcMem.blocks[0].valid") == (
        ("scoreboard", "observe"),
        ("coverage", "observe"),
    )
    assert ownership.driver_of("pcMem.blocks[0].valid") is None
