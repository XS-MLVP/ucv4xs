"""Bundle port mapping and ownership self-checks (real DUT plus negative controls)."""

from types import SimpleNamespace

import pytest

from env.bundle import (
    DATA_INPUT_PORTS,
    PORT_SPECS,
    PortMappingError,
    PortOwnershipError,
    audit_dut_ports,
    bind_dut,
)


class FakeSignal:
    def __init__(self, width, direction):
        self._width = width
        self._direction = direction

    def W(self):
        return self._width

    def IsInIO(self):
        return self._direction == "input"

    def IsOutIO(self):
        return self._direction == "output"

    def IsBiIO(self):
        return self._direction == "bi"

    def BindNativeData(self, addr):
        return None


def make_fake_dut(**overrides):
    fields = {}
    for spec in PORT_SPECS:
        fields[spec.name] = FakeSignal(spec.width, spec.direction)
    fields.update(overrides)
    return SimpleNamespace(**fields)


@pytest.mark.selftest
def test_bundle_positive(native_dut):
    ports = bind_dut(native_dut)
    assert ports.audit == {
        spec.name: {
            "direction": spec.direction,
            "width": spec.width,
            "owner_role": spec.owner_role,
        }
        for spec in PORT_SPECS
    }
    assert tuple(ports.full.keys()) == tuple(spec.name for spec in PORT_SPECS)
    assert tuple(ports.data_inputs.keys()) == DATA_INPUT_PORTS
    assert tuple(ports.outputs.keys()) == (
        "io_allocateSlot_0",
        "io_allocateSlot_1",
        "io_allocateSlot_2",
    )
    assert ports.sample_outputs().as_dict().keys() == set(ports.outputs.keys())

    ports.claim_driver("caller", DATA_INPUT_PORTS)
    ports.claim_observer("monitor", tuple(ports.outputs.keys()))
    ports.drive_data_inputs("caller", free_bitmap=0x3F, allocate_count=1)
    assert native_dut.io_freeBitmap.U() == 0x3F
    assert native_dut.io_allocateCount.U() == 1

    ports.claim_driver("reset_drv", ("reset",))
    ports.drive_reset("reset_drv", 1)
    assert native_dut.reset.U() == 1
    assert ports.claims.driver_of("io_freeBitmap") == "caller"
    assert ports.claims.observer_of("io_allocateSlot_0") == "monitor"


@pytest.mark.selftest
def test_bundle_rejects_conflicts(native_dut):
    ports = bind_dut(native_dut)
    ports.claim_driver("caller", DATA_INPUT_PORTS)

    with pytest.raises(PortOwnershipError):
        ports.claim_driver("other", ("io_freeBitmap",))
    with pytest.raises(PortOwnershipError):
        ports.claim_driver("bad", ("io_allocateSlot_0",))
    with pytest.raises(PortOwnershipError):
        ports.claim_driver("other", ("unknown_port",))
    with pytest.raises(PortOwnershipError):
        ports.drive_data_inputs("other", free_bitmap=1, allocate_count=0)
    with pytest.raises(PortOwnershipError):
        ports.claim_observer("mon_a", ("io_allocateSlot_0",))
        ports.claim_observer("mon_b", ("io_allocateSlot_0",))

    with pytest.raises(ValueError):
        ports.drive_data_inputs("caller", free_bitmap=-1, allocate_count=0)
    with pytest.raises(ValueError):
        ports.drive_data_inputs("caller", free_bitmap=1 << 36, allocate_count=0)
    with pytest.raises(ValueError):
        ports.drive_data_inputs("caller", free_bitmap=0, allocate_count=4)
    assert native_dut.io_freeBitmap.U() == 0
    assert native_dut.io_allocateCount.U() == 0

    with pytest.raises(ValueError):
        ports.data_inputs.drive({"io_freeBitmap": 1})
    with pytest.raises(ValueError):
        ports.outputs.drive(
            {
                "io_allocateSlot_0": 1,
                "io_allocateSlot_1": 1,
                "io_allocateSlot_2": 1,
            }
        )


@pytest.mark.selftest
def test_bundle_audit_rejects_mapped_port_mismatch():
    audit_dut_ports(make_fake_dut())

    fake = make_fake_dut()
    delattr(fake, "io_allocateCount")
    with pytest.raises(PortMappingError, match="missing expected"):
        audit_dut_ports(fake)

    with pytest.raises(PortMappingError, match="width mismatch"):
        audit_dut_ports(make_fake_dut(io_allocateCount=FakeSignal(3, "input")))

    with pytest.raises(PortMappingError, match="direction mismatch"):
        audit_dut_ports(make_fake_dut(io_allocateSlot_0=FakeSignal(6, "input")))

    with pytest.raises(PortMappingError, match="unexpected extra"):
        audit_dut_ports(make_fake_dut(extra_pin=FakeSignal(1, "output")))
