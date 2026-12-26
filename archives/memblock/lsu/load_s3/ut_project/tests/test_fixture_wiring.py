"""Fixture and port-bundle wiring self-checks (facility only, not DUT credit)."""

import pytest

from env import (
    ClaimConflictError,
    ClockOwnershipError,
    DirectionMismatchError,
    DuplicatePortError,
    ExtraPortError,
    IllegalDriveError,
    LoadUnitS3Bundle,
    MissingFieldError,
    MissingPortError,
    OwnershipRegistry,
    ValueRangeError,
    WidthMismatchError,
)


class _DictProxy:
    """Minimal attribute container used to inject contract faults."""

    def __init__(self, attributes):
        self.__dict__.update(attributes)


def _port_attributes(dut):
    return {
        name: value
        for name, value in vars(dut).items()
        if callable(getattr(value, "IsInIO", None))
        and callable(getattr(value, "IsOutIO", None))
    }


@pytest.mark.selftest
def test_native_dut_fixture_is_real_loadunits3(native_dut):
    assert type(native_dut).__name__ == "DUTLoadUnitS3"
    assert hasattr(native_dut, "GetXClock")
    assert hasattr(native_dut, "io_pipeIn_valid")


@pytest.mark.selftest
def test_bundle_binds_all_real_exported_ports(loadunits3_bundle, native_dut):
    bundle = loadunits3_bundle
    summary = bundle.summary()
    assert summary["total_ports"] == 383
    assert summary["inputs"] == 147
    assert summary["outputs"] == 236
    assert summary["clock_ports"] == ["clock"]
    channels = bundle.channels()
    for expected_channel in (
        "clock_reset",
        "pipeIn",
        "pipeOut",
        "redirect",
        "unalignConcat",
        "dcache",
        "fastReplay",
        "lqWrite",
        "rollback",
        "exceptionInfo",
        "csrCtrl",
    ):
        assert expected_channel in channels
    snapshot = bundle.sample()
    assert len(snapshot) == 383
    assert set(snapshot) == set(bundle.spec_by_name)
    assert snapshot["clock"] == 0
    # Every sampled value comes from the real port; no field is silently defaulted.
    for name, spec in bundle.spec_by_name.items():
        value = snapshot[name]
        assert value is None or (isinstance(value, int) and 0 <= value < (1 << spec.width))
    # Direction and width contract is checked against the live DUT ports.
    assert bundle.spec_by_name["io_vldS3WakeUp_pdest"].width == 7
    assert bundle.spec_by_name["io_pipeIn_bits_entrance"].width == 8
    assert bundle.spec_by_name["io_pipeIn_valid"].is_input
    assert bundle.spec_by_name["io_pipeOut_valid"].is_output


@pytest.mark.selftest
def test_bundle_rejects_missing_port(native_dut):
    attrs = _port_attributes(native_dut)
    attrs.pop("io_pipeIn_valid")
    with pytest.raises(MissingPortError, match="io_pipeIn_valid"):
        LoadUnitS3Bundle(_DictProxy(attrs))


@pytest.mark.selftest
def test_bundle_rejects_extra_port(native_dut):
    attrs = _port_attributes(native_dut)
    attrs["io_unexpected_extra_port"] = native_dut.io_pipeIn_valid
    with pytest.raises(ExtraPortError, match="io_unexpected_extra_port"):
        LoadUnitS3Bundle(_DictProxy(attrs))


@pytest.mark.selftest
def test_bundle_rejects_direction_mismatch(native_dut):
    attrs = _port_attributes(native_dut)
    attrs["io_pipeIn_valid"] = native_dut.io_pipeOut_valid
    with pytest.raises(DirectionMismatchError, match="io_pipeIn_valid"):
        LoadUnitS3Bundle(_DictProxy(attrs))


@pytest.mark.selftest
def test_bundle_rejects_width_mismatch(native_dut):
    attrs = _port_attributes(native_dut)
    attrs["io_pipeIn_bits_entrance"] = native_dut.io_pipeIn_bits_accessType_instrType
    with pytest.raises(WidthMismatchError, match="io_pipeIn_bits_entrance"):
        LoadUnitS3Bundle(_DictProxy(attrs))


@pytest.mark.selftest
def test_bundle_rejects_duplicate_and_illegal_drives(loadunits3_bundle):
    bundle = loadunits3_bundle
    with pytest.raises(DuplicatePortError, match="io_pipeIn_valid"):
        bundle.write_inputs([("io_pipeIn_valid", 1), ("io_pipeIn_valid", 0)])
    with pytest.raises(IllegalDriveError, match="io_pipeOut_valid"):
        bundle.write_inputs({"io_pipeOut_valid": 1})
    with pytest.raises(ClockOwnershipError, match="clock"):
        bundle.write_inputs({"clock": 1})
    with pytest.raises(ValueRangeError, match="io_pipeIn_bits_entrance"):
        bundle.write_inputs({"io_pipeIn_bits_entrance": 0x100})
    idle = bundle.idle_inputs()
    assert len(idle) == 146  # 147 inputs minus the XClock-owned clock pin
    missing = dict(idle)
    missing.pop("io_pipeIn_valid")
    with pytest.raises(MissingFieldError, match="io_pipeIn_valid"):
        bundle.drive_inputs(missing)


@pytest.mark.selftest
def test_ownership_registry_rejects_claim_conflict(loadunits3_bundle):
    bundle = loadunits3_bundle
    registry = OwnershipRegistry()
    registry.claim("xclock_backend", bundle.clock_ports)
    registry.claim("input_driver", bundle.drivable_input_ports)
    assert registry.owner_of("clock") == "xclock_backend"
    assert registry.owner_of("io_pipeIn_valid") == "input_driver"
    with pytest.raises(ClaimConflictError, match="io_pipeIn_valid"):
        registry.claim("second_driver", ["io_pipeIn_valid"])
    with pytest.raises(ClaimConflictError, match="clock"):
        registry.claim("second_driver", ["clock"])
    registry.release("input_driver")
    registry.claim("replacement_driver", ["io_pipeIn_valid"])
