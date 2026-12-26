"""Self-checks for the AMOALU Bundle port mapping and ownership contract.

These checks validate the environment binding layer only; they do not count
as DUT functional coverage credit.  Positive controls use the real native
AMOALU DUT; negative controls inject missing/wrong ports, duplicate claims and
incomplete drives to prove that failures are rejected instead of zero-filled.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from env.bundle import (
    AMOALU_ALL_PORTS,
    AMOALU_INPUT_PORTS,
    AMOALU_OUTPUT_PORTS,
    AMOALU_PORT_SPECS,
    AmoaluBundle,
    BundleBindingError,
    DirectionMismatchError,
    MissingPortError,
    PortOwnership,
    PortOwnershipError,
    WidthMismatchError,
    validate_dut_ports,
)


class _FakePort:
    def __init__(self, width: int, is_output: bool):
        self._width = width
        self._is_output = is_output
        self.value = 0

    def W(self) -> int:
        return self._width

    def IsOutIO(self) -> bool:
        return self._is_output


def _fake_dut(**overrides):
    ports = {
        "io_mask": _FakePort(8, False),
        "io_cmd": _FakePort(5, False),
        "io_lhs": _FakePort(64, False),
        "io_rhs": _FakePort(64, False),
        "io_out": _FakePort(64, True),
    }
    ports.update(overrides)
    return SimpleNamespace(**ports)


@pytest.mark.selftest
def test_bundle_binds_real_amoalu_ports_and_samples_same_tick(native_dut):
    bundle = AmoaluBundle.bind_dut(native_dut)
    assert tuple(bundle.keys()) == AMOALU_ALL_PORTS
    assert tuple(bundle.input_fields.keys()) == AMOALU_INPUT_PORTS
    assert tuple(bundle.output_fields.keys()) == AMOALU_OUTPUT_PORTS
    assert {spec.name: (spec.direction, spec.width) for spec in AMOALU_PORT_SPECS} == {
        "io_mask": ("input", 8),
        "io_cmd": ("input", 5),
        "io_lhs": ("input", 64),
        "io_rhs": ("input", 64),
        "io_out": ("output", 64),
    }
    # Driving is rejected until a driver claims the inputs.
    with pytest.raises(PortOwnershipError):
        bundle.drive_inputs(
            {
                "io_mask": 0xFF,
                "io_cmd": 0x9,
                "io_lhs": 0x0F0F0F0F0F0F0F0F,
                "io_rhs": 0xF0F0F0F0F0F0F0F0,
            },
            owner="driver",
        )
    bundle.claim_driver("driver")
    lhs = 0x0F0F0F0F0F0F0F0F
    rhs = 0xF0F0F0F0F0F0F0F0
    bundle.drive_inputs(
        {"io_mask": 0xFF, "io_cmd": 0x9, "io_lhs": lhs, "io_rhs": rhs},
        owner="driver",
    )
    native_dut.Step(1)
    snapshot = bundle.sample_snapshot()
    assert snapshot["io_mask"] == 0xFF
    assert snapshot["io_cmd"] == 0x9
    assert snapshot["io_lhs"] == lhs
    assert snapshot["io_rhs"] == rhs
    assert snapshot["io_out"] == (lhs ^ rhs)
    assert bundle.release_driver("driver") == AMOALU_INPUT_PORTS


@pytest.mark.selftest
def test_validate_rejects_missing_wrong_width_wrong_direction_and_extra_port():
    validate_dut_ports(_fake_dut())

    with pytest.raises(MissingPortError) as missing:
        validate_dut_ports(
            SimpleNamespace(
                io_mask=_FakePort(8, False),
                io_cmd=_FakePort(5, False),
                io_lhs=_FakePort(64, False),
                io_out=_FakePort(64, True),
            )
        )
    assert "io_rhs" in str(missing.value)

    with pytest.raises(WidthMismatchError) as width:
        validate_dut_ports(_fake_dut(io_lhs=_FakePort(32, False)))
    assert "io_lhs" in str(width.value)

    with pytest.raises(DirectionMismatchError) as direction:
        validate_dut_ports(_fake_dut(io_out=_FakePort(64, False)))
    assert "io_out" in str(direction.value)

    xport = SimpleNamespace(
        GetKeys=lambda: ("io_mask", "io_cmd", "io_lhs", "io_rhs", "io_out", "io_extra")
    )
    extra_dut = _fake_dut()
    extra_dut.GetXPort = lambda: xport
    with pytest.raises(BundleBindingError) as extra:
        validate_dut_ports(extra_dut)
    assert "io_extra" in str(extra.value)

    # out_unmasked is declared in Chisel but not exported; it must not appear.
    with pytest.raises(BundleBindingError):
        AmoaluBundle.bind_dut(
            SimpleNamespace(
                io_mask=_FakePort(8, False),
                io_cmd=_FakePort(5, False),
                io_lhs=_FakePort(64, False),
                io_rhs=_FakePort(64, False),
                io_out=_FakePort(64, True),
                out_unmasked=_FakePort(64, True),
            )
        )


@pytest.mark.selftest
def test_port_ownership_rejects_duplicate_claim_and_conflict():
    ownership = PortOwnership()
    assert ownership.claim("driver_a", AMOALU_INPUT_PORTS) == AMOALU_INPUT_PORTS
    assert ownership.owners == {
        "io_mask": "driver_a",
        "io_cmd": "driver_a",
        "io_lhs": "driver_a",
        "io_rhs": "driver_a",
    }
    # Duplicate claim by the same owner is rejected.
    with pytest.raises(PortOwnershipError):
        ownership.claim("driver_a", ("io_mask",))
    # Claim conflict with another owner is rejected and names the port.
    with pytest.raises(PortOwnershipError) as conflict:
        ownership.claim("driver_b", ("io_lhs",))
    assert "io_lhs" in str(conflict.value)
    # Output ports are monitor-only.
    with pytest.raises(PortOwnershipError):
        ownership.claim("driver_b", ("io_out",))
    with pytest.raises(PortOwnershipError):
        ownership.claim("driver_b", ("io_unknown",))
    with pytest.raises(PortOwnershipError):
        ownership.assert_owner("driver_b", ("io_mask",))
    ownership.assert_owner("driver_a", AMOALU_INPUT_PORTS)
    assert ownership.release("driver_a") == AMOALU_INPUT_PORTS
    assert ownership.owners == {}
    assert ownership.release("driver_a") == ()
    assert ownership.claim("driver_b", ("io_mask",)) == ("io_mask",)
    with pytest.raises(PortOwnershipError):
        ownership.release("driver_b", ("io_cmd",))


@pytest.mark.selftest
def test_drive_inputs_rejects_incomplete_extra_or_wrong_owner(native_dut):
    bundle = AmoaluBundle.bind_dut(native_dut)
    bundle.claim_driver("driver_a")
    with pytest.raises(BundleBindingError) as missing:
        bundle.drive_inputs(
            {"io_mask": 1, "io_cmd": 8, "io_lhs": 0x10}, owner="driver_a"
        )
    assert "io_rhs" in str(missing.value)
    with pytest.raises(BundleBindingError) as extra:
        bundle.drive_inputs(
            {
                "io_mask": 1,
                "io_cmd": 8,
                "io_lhs": 0x10,
                "io_rhs": 0x20,
                "io_out": 0,
            },
            owner="driver_a",
        )
    assert "io_out" in str(extra.value)
    with pytest.raises(PortOwnershipError):
        bundle.drive_inputs(
            {"io_mask": 1, "io_cmd": 8, "io_lhs": 0x10, "io_rhs": 0x20},
            owner="driver_b",
        )
    # The real DUT output leaf cannot be driven even via Toffee's Bundle.drive.
    with pytest.raises(ValueError):
        bundle.drive(
            {
                "io_mask": 1,
                "io_cmd": 8,
                "io_lhs": 0x10,
                "io_rhs": 0x20,
                "io_out": 0,
            }
        )
    bundle.release_driver("driver_a")
