"""Environment Bundle mapping and ownership self-checks (no DUT credit).

Positive control binds the real exported wrapper through Toffee Bundle and
checks every field's direction/width and unique owner.  Single-error controls
cover a missing pin, an unmapped extra pin, direction/width mismatches and a
duplicate ownership claim at the exact boundary where each must fail.
"""

from __future__ import annotations

import types

import pytest

from env import (
    PortClaimConflict,
    PortMapError,
    PortOwnership,
    PortSpec,
    bind_dut_ports,
    validate_exported_ports,
)


class _StubPin:
    def __init__(self, width: int, is_output: bool) -> None:
        self._width = width
        self._is_output = is_output
        self.value = 0

    def W(self) -> int:
        return self._width

    def U(self) -> int:
        return self.value

    def IsOutIO(self) -> bool:
        return self._is_output

    def IsReadonly(self) -> bool:
        return False

    def Set(self, value: int) -> None:
        self.value = value


def _stub_dut(specs):
    namespace = types.SimpleNamespace()
    for spec in specs:
        setattr(namespace, spec.pin, _StubPin(spec.width, spec.direction == "out"))
    return namespace


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_port_mapping_positive_and_error_controls(native_dut):
    ports = bind_dut_ports(native_dut)
    specs = ports.ownership.specs()

    # Positive: exact exported pin count, directions, widths and unique owners.
    assert len(specs) == 14 + 2 * 56
    assert len(ports.write_ports) == 3
    assert len(ports.query_ports) == 2
    assert len(ports.masks) == 2
    assert len(ports.masks[0]["slots"]) == 56
    assert len(list(ports.root.leaves())) == len(specs)
    assert ports.write_ports[0]["wen"].W() == 0 or ports.write_ports[0]["wen"].W() == 1
    assert ports.write_ports[0]["waddr"].W() == 6
    assert ports.write_ports[2]["wdata"].W() == 24
    assert ports.query_ports[1]["mdata"].W() == 24
    assert ports.ownership.owner_of("clock") == "execution.clock"
    assert ports.ownership.owner_of("io_wen_0") == "write_port[0]"
    assert ports.ownership.owner_of("io_violationMdata_1") == "query_port[1]"
    assert ports.ownership.owner_of("io_violationMmask_1_55") == "output_monitor"
    with pytest.raises(PortMapError, match="no registered owner"):
        ports.ownership.owner_of("io_missing_owner_pin")

    # Single-error control: missing required pin must error, not zero-fill.
    missing = _stub_dut(specs)
    delattr(missing, "io_wen_2")
    with pytest.raises(PortMapError, match="io_wen_2"):
        validate_exported_ports(missing, specs)

    # Single-error control: unmapped exported pin must error.
    extra = _stub_dut(specs)
    setattr(extra, "io_unexpected_pin", _StubPin(1, False))
    with pytest.raises(PortMapError, match="io_unexpected_pin"):
        validate_exported_ports(extra, specs)

    # Single-error control: direction mismatch.
    wrong_dir = _stub_dut(specs)
    setattr(wrong_dir, "io_wen_0", _StubPin(1, True))
    with pytest.raises(PortMapError, match="direction mismatch"):
        validate_exported_ports(wrong_dir, specs)

    # Single-error control: width mismatch.
    wrong_width = _stub_dut(specs)
    setattr(wrong_width, "io_waddr_1", _StubPin(5, False))
    with pytest.raises(PortMapError, match="width mismatch"):
        validate_exported_ports(wrong_width, specs)

    # Single-error control: duplicate ownership claim.
    ownership = validate_exported_ports(_stub_dut(specs), specs)
    with pytest.raises(PortClaimConflict, match="already claimed"):
        ownership.claim(PortSpec("io_wen_0", "in", 1, "second_owner"))
    assert ownership.owner_of("io_wen_0") == "write_port[0]"
    assert len(ownership) == len(specs)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ownership_registry_rejects_duplicate_owner_claim():
    registry = PortOwnership()
    spec = PortSpec("io_wen_1", "in", 1, "write_port[1]")
    registry.claim(spec)
    with pytest.raises(PortClaimConflict, match="already claimed"):
        registry.claim(spec)
    assert registry.owner_of("io_wen_1") == "write_port[1]"
