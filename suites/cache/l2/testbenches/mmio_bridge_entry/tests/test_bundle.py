"""Port-contract controls for the current native MMIOBridgeEntry export."""

from types import SimpleNamespace

import pytest
from toffee import Agent, Execution

from suites.cache.l2.testbenches.mmio_bridge_entry.env import (
    DRIVEN_PORTS,
    NativeClockBackend,
    PORTS,
    bind_bundle,
)
from suites.cache.l2.testbenches.mmio_bridge_entry.env.driver import InputDriver, reset_image, validate_drive_image


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_bundle_binding(mmio_bridge_entry_native_dut):
    ports = bind_bundle(mmio_bridge_entry_native_dut)
    snapshot = ports.sample()
    assert len(tuple(ports.leaves())) == 64
    assert len(PORTS) == 64
    assert len(DRIVEN_PORTS) == 28
    assert "clock" not in DRIVEN_PORTS
    assert snapshot["clock"].width == 1
    assert snapshot["io_chi_rx_dat_bits_data"].width == 256
    assert snapshot["io_chi_tx_dat_bits_data"].width == 256


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    'field,substitute,error',
    [
        ("io_req_bits_source", None,
         "missing MMIOBridgeEntry field io_req_bits_source"),
        ("io_req_bits_source", "io_req_bits_size",
         "io_req_bits_source width"),
        ("io_resp_valid", "io_req_valid",
         "io_resp_valid direction"),
        ("io_req_bits_user_memPageType_NC",
         "io_req_bits_user_memBackType_MM",
         "duplicate MMIOBridgeEntry pin"),
    ],
    ids=("missing", "width", "direction", "alias"),
)
def test_invalid_native_binding(mmio_bridge_entry_native_dut, field, substitute, error):
    # Alter only the Python binding view; the generated wrapper stays intact.
    view = SimpleNamespace(**vars(mmio_bridge_entry_native_dut))
    pin = getattr(mmio_bridge_entry_native_dut, substitute) if substitute is not None else None
    setattr(view, field, pin)
    with pytest.raises(ValueError, match=error):
        bind_bundle(view)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_unexpected_native_port_is_rejected(mmio_bridge_entry_native_dut):
    class ExtendedXPort:
        def __init__(self, wrapped):
            self._wrapped = wrapped

        def GetKeys(self):
            return [*self._wrapped.GetKeys(), "io_rogue"]

        def Get(self, name):
            return self._wrapped.Get(name)

    view = SimpleNamespace(**vars(mmio_bridge_entry_native_dut))
    view.xport = ExtendedXPort(mmio_bridge_entry_native_dut.xport)
    with pytest.raises(ValueError, match=r"unexpected=.*'io_rogue'"):
        bind_bundle(view)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_drive_image_rejects_missing_extra_and_narrow_values():
    image = reset_image(False)
    missing = validate_drive_image(image)
    assert set(missing) == set(DRIVEN_PORTS)

    with pytest.raises(ValueError, match="missing="):
        validate_drive_image({})
    with pytest.raises(ValueError, match=r"unexpected=.*'clock'"):
        validate_drive_image({**image, "clock": 0})
    with pytest.raises(ValueError, match="io_req_bits_source.*5-bit"):
        validate_drive_image({**image, "io_req_bits_source": 32})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_input_claim_conflict(mmio_bridge_entry_native_dut):
    ports = bind_bundle(mmio_bridge_entry_native_dut)
    backend = NativeClockBackend(mmio_bridge_entry_native_dut.GetXClock())
    try:
        async with Execution(backend, agents=[Agent("mmio_bridge_entry", driver=InputDriver(ports))]):
            contender = InputDriver(ports)
            with pytest.raises(
                (RuntimeError, ValueError),
                match=r"(?i)claim|already|conflict",
            ):
                async with contender:
                    pytest.fail("two drivers acquired the same input bank")
    finally:
        backend.close()
