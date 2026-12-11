"""Port-contract controls using the registered native MMIOBridgeEntry export."""

from types import SimpleNamespace

import pytest
from toffee import Execution, XCommClockBackend

from suites.cache.l2.testbenches.mmio_bridge_entry.env import bind_bundle
from suites.cache.l2.testbenches.mmio_bridge_entry.env.driver import InputDriver


pytestmark = pytest.mark.envcheck


@pytest.mark.selftest
def test_native_bundle_binding(mmio_native_dut):
    ports = bind_bundle(mmio_native_dut)
    snapshot = ports.sample()
    assert len(tuple(ports.leaves())) == 64
    assert snapshot["clock"].width == 1
    assert snapshot["io_chi_rx_dat_bits_data"].width == 256
    assert snapshot["io_chi_tx_dat_bits_data"].width == 256


@pytest.mark.selftest
@pytest.mark.parametrize(
    "field, substitute, error",
    [
        ("io_req_bits_source", None, "missing MMIOBridgeEntry field io_req_bits_source"),
        ("io_req_bits_source", "io_req_bits_size", "io_req_bits_source width"),
        ("io_resp_valid", "io_req_valid", "io_resp_valid direction"),
        ("io_req_bits_user_memPageType_NC", "io_req_bits_user_memBackType_MM",
         "duplicate MMIOBridgeEntry pin"),
    ],
    ids=("missing", "width", "direction", "alias"),
)
def test_invalid_native_binding(mmio_native_dut, field, substitute, error):
    # Alter the Python binding view; the generated wrapper and its pins stay intact.
    view = SimpleNamespace(**vars(mmio_native_dut))
    pin = getattr(mmio_native_dut, substitute) if substitute is not None else None
    setattr(view, field, pin)
    with pytest.raises(ValueError, match=error):
        bind_bundle(view)


@pytest.mark.selftest
async def test_native_input_claim_conflict(mmio_native_dut):
    ports = bind_bundle(mmio_native_dut)
    backend = XCommClockBackend(mmio_native_dut.GetXClock())
    try:
        async with Execution(backend, drivers=[InputDriver(ports)]):
            contender = InputDriver(ports)
            with pytest.raises((RuntimeError, ValueError), match=r"(?i)claim|already|conflict"):
                async with contender:
                    pytest.fail("two drivers acquired io_req_valid")
    finally:
        backend.close()
